# SPDX-License-Identifier: GPL-2.0-or-later
"""The fix round's points with simulated mouse and keys in a 1300x800 window. -- <backend> <tag> <scenario>
modes: leaving Asset Edit Mode (and the wizard) by the dropdown, the mode keys, the pie and by making another object active
legs:  a Leg dropped on trousers that hold both legs          hips: a Spine on a character with a separate hips piece
head:  a Spine on a quadruped whose head is drawn apart"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_e as E
import bpy
from mathutils import Vector
from bfa_rigging import drop, adjust as A, flat_ui as FU, entry, partedit as P, wizard as W

SCEN = L.ARGS[2]
BUTTON, DROPDOWN = (133, 733), (75, 733)          # window coordinates at UI scale 1.0: the button beside "Edit Mode", the dropdown
ITEM = dict(OBJECT=(90, 700), EDIT=(85, 678), POSE=(86, 656))          # the entries of the open dropdown
EMPTY = (700, 420)


def T():
    t = json.load(open(bpy.data.filepath[:-6] + ".json"))
    if "limbs" in t:
        t["joints"] = {k: {n: v["co"] for n, v in s["joints"].items()} for k, s in t["limbs"].items()}
    return t


def meshes():
    return [o for o in bpy.context.scene.objects if o.type == 'MESH' and not o.hide_viewport]


def mid(ob):
    return sum((ob.matrix_world @ Vector(c) for c in ob.bound_box), Vector()) / 8


def setup():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    w, a = L.area3d()
    a.spaces[0].shading.type = 'MATERIAL'
    yield from L.frame_on(meshes(), 'FRONT', height_px=430)
    yield from E.add_armature_assets()
    yield L.sleep(0.8)
    L.check("Armature Edit Mode with the shelf", bpy.context.mode == 'EDIT_ARMATURE', mode=bpy.context.mode)


def arm_ob():
    return next(o for o in bpy.data.objects if o.type == 'ARMATURE')


def enter(want_wizard):
    """the button beside the dropdown, by a click; the wizard's questions are left for Asset Edit Mode itself when that is wanted"""
    yield from E.click(BUTTON, settle=1.2)
    if W.active() and not want_wizard:
        w, a = L.area3d()
        with bpy.context.temp_override(window=w, area=a, region=L.region(a, 'WINDOW')):
            W.leave(bpy.context)
        entry.watch_mode()
        yield L.sleep(0.6)


def left_in(mode, how):
    ob = arm_ob()
    L.check(how + ": leaves Asset Edit Mode into " + mode, not entry.in_asset_mode() and ob.mode == mode and bpy.context.view_layer.objects.active == ob,
            asset=entry.in_asset_mode(), mode=ob.mode, active=bpy.context.view_layer.objects.active.name)


def pick(mode):
    yield from E.click(DROPDOWN, settle=0.8)
    yield from E.click(ITEM[mode], settle=1.2)


def back_to_edit():
    if bpy.context.mode != 'EDIT_ARMATURE':
        yield from pick('EDIT')


KEYS = dict(OBJECT=('ONE', {}), EDIT=('TWO', {}), POSE=('TWO', dict(shift=True)))          # the Bforartists keymap's mode keys (Tab toggles overlays there)


def key_mode(mode):
    k, mods = KEYS[mode]
    yield from E.key(k, *EMPTY, **mods)
    yield L.sleep(0.8)


def enter_checked(want_wizard):
    yield from enter(want_wizard)
    L.check("entered " + ("the wizard" if want_wizard else "Asset Edit Mode"), entry.in_asset_mode() and W.active() == want_wizard, wizard=W.active(), asset=P.active(), mode=bpy.context.mode)


def modes():
    yield from setup()
    # the wizard (the starter armature): the armature is hidden
    yield from enter(True)
    L.check("the button opens the wizard", W.active(), wizard=W.active())
    L.screenshot("01_wizard_lit")
    yield from E.click(DROPDOWN, settle=0.8)
    L.screenshot("02_wizard_dropdown")
    yield from E.click(ITEM['EDIT'], settle=1.2)
    left_in('EDIT', "wizard, dropdown Edit Mode")
    for m in ('OBJECT', 'POSE'):
        yield from back_to_edit()
        yield from enter(True)
        yield from pick(m)
        left_in(m, "wizard, dropdown %s" % m)
    for m in ('OBJECT', 'EDIT', 'POSE'):
        yield from back_to_edit()
        yield from enter_checked(True)
        yield from key_mode(m)
        left_in(m, "wizard, key for %s" % m)
    # Asset Edit Mode itself
    for m in ('OBJECT', 'POSE', 'EDIT'):
        yield from back_to_edit()
        yield from enter_checked(False)
        if m == 'OBJECT':
            L.screenshot("03_asset_edit_lit")
            yield from E.click(DROPDOWN, settle=0.8)
            L.screenshot("04_asset_edit_dropdown")
            yield from E.key('ESC', *DROPDOWN)
            L.check("closing the dropdown keeps the mode", entry.in_asset_mode())
        yield from pick(m)
        left_in(m, "dropdown %s" % m)
        L.screenshot("05_after_%s" % m.lower())
    for m in ('OBJECT', 'EDIT', 'POSE'):
        yield from back_to_edit()
        yield from enter_checked(False)
        yield from key_mode(m)
        left_in(m, "key for %s" % m)
    yield from back_to_edit()
    yield from enter_checked(False)
    w, a = L.area3d()
    L.send('MOUSEMOVE', 'NOTHING', 600, 420)
    yield L.sleep(0.3)
    with bpy.context.temp_override(window=w, area=a, region=L.region(a, 'WINDOW')):
        bpy.ops.wm.call_menu_pie('INVOKE_DEFAULT', name="VIEW3D_MT_object_mode_pie")
    yield L.sleep(0.8)
    L.screenshot("06_pie")
    yield from E.click((500, 420), settle=1.2)          # the pie's left entry is the first mode: Object Mode
    left_in('OBJECT', "pie Object Mode")
    yield from back_to_edit()
    yield from enter_checked(False)
    torso = next(o for o in meshes() if "torso" in o.name.lower())
    yield from E.click(L.view_to_window(mid(torso)), settle=0.4)
    yield L.sleep(0.5)
    L.screenshot("07_other_object")
    act = bpy.context.view_layer.objects.active
    L.check("another object made active: the mode is left, the object stays active", not entry.in_asset_mode() and act == torso, asset=entry.in_asset_mode(), active=act.name)
    import bl_ui.space_view3d as sv
    L.check("the dropdown has its own operator again", sv.VIEW3D_HT_header.mode_operator == "object.mode_set", operator=sv.VIEW3D_HT_header.mode_operator)


def legs():
    yield from setup()
    t = T()
    J = [Vector(v) for v in t["joints"]["leg.L"].values()]
    p = L.view_to_window(J[0].lerp(J[1], 0.7))
    yield from L.drag_part("leg", p)
    yield L.sleep(0.8)
    st = L.state()
    L.screenshot("01_drag")
    L.check("both legs in one piece: said while dragging", st.get("flat") is None and "both legs are one piece" in str(st.get("flat_refused")), reason=st.get("flat_refused"))
    yield from L.release_at(p)
    yield L.sleep(0.6)
    L.screenshot("02_released")
    L.check("nothing built, no adjust mode", not A.active() and len(arm_ob().data.edit_bones) == 1)


def hips():
    yield from setup()
    chest = next(o for o in meshes() if o.name.split(".")[0] in ("trunk", "chest", "torso"))
    p = L.view_to_window(mid(chest))
    yield from L.drag_part("spine", p)
    yield L.sleep(0.8)
    yield from L.release_at(p)
    yield L.sleep(1.0)
    m = FU.model()
    L.screenshot("01_spine")
    L.check("the spine takes the hips piece and the head", m is not None and "hips" in m["chosen"] and "head" in m["chosen"] and "hips" in m["slots"][0], slots=m and m["slots"])


def head():
    bpy.data.objects["head"].location += Vector((0.17, 0, 0.1))
    yield from setup()
    body = bpy.data.objects["body"]
    p = L.view_to_window(mid(body))
    yield from L.drag_part("spine", p)
    yield L.sleep(0.8)
    yield from L.release_at(p)
    yield L.sleep(1.0)
    m = FU.model()
    L.screenshot("01_apart")
    L.check("the head drawn apart is offered, not taken", m is not None and m.get("apart") == ["head"] and "head" not in m["chosen"])
    yield from E.click(L.view_to_window(mid(bpy.data.objects["head"])), settle=1.0)
    L.screenshot("02_clicked_in")
    L.check("one click takes it in", "head" in FU.model()["chosen"], chosen=FU.model()["chosen"])


L.run(dict(modes=modes, legs=legs, hips=hips, head=head)[SCEN])
