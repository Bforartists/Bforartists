# SPDX-License-Identifier: GPL-2.0-or-later
"""W8 (live, #7382): moving about in the wizard on the hand-made arm (wz_arm.blend): Enter, Backspace, Ctrl+Z, Skip, the attach click and the socket click, Esc, leaving through
the mode list, the mode pie, and the tool settings bar in a narrow viewport. -- <backend> <tag>"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import live_boot
except BaseException:
    import traceback; traceback.print_exc(); os._exit(1)
import live_lib as L
import live_e as E
import live_ui as U
import bpy
from mathutils import Vector
from bfa_rigging import wizard as Z, partedit as P, contract as C

INFO = json.load(open(os.path.join(L.W, "blend", "wz_arm.json")))


def mode_menu(item_y, x=100):
    yield from E.click((63, 733))
    yield from E.click((x, item_y), settle=1.2)


def card(key):
    with L.override():
        cards = Z.cards(bpy.context.area, bpy.context.region)
        ox, oy = bpy.context.region.x, bpy.context.region.y
    x, y, w, h = next((x, y, w, h) for t, x, y, w, h in cards if t == key)
    yield from E.click((int(ox + x + w / 2), int(oy + y + h / 2)))
    L.send('MOUSEMOVE', 'NOTHING', 600, 300)
    yield L.sleep(0.2)


def button(name):
    p = U.find(name)
    L.check("button %r found" % name, p is not None)
    yield from E.click(p)
    L.send('MOUSEMOVE', 'NOTHING', 600, 300)
    yield L.sleep(0.2)


def where(i):
    p = L.view_to_window(Z.rig_of().matrix_world @ Z.place_pos(Z.WZ["joints"][i]))
    return int(p[0]), int(p[1])


def restored(rig):
    return not rig.hide_get() and rig.data.pose_position == 'POSE' and not Z.active()


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    rig = bpy.data.objects[INFO["rig"]]
    L.set_selected([rig])
    yield from L.frame_on([rig], 'FRONT', height_px=200, centre_px=(470, 450))
    yield from mode_menu(660)
    L.check("wizard from the mode list", Z.active() and Z.step() == "what", step=Z.step() if Z.active() else None)
    yield from card("arm")
    L.check("Arm card", Z.active() and Z.step() == "bend" and Z.bend_index() == 0, step=Z.step())
    yield from E.key('RET', 600, 300)
    L.check("Enter is Next", Z.step() == "bend" and Z.bend_index() == 1, index=Z.bend_index())
    yield from E.key('BACK_SPACE', 600, 300)
    L.check("Backspace is Back", Z.step() == "bend" and Z.bend_index() == 0, index=Z.bend_index())
    yield from E.key('RET', 600, 300)
    yield from E.key('Z', 600, 300, ctrl=True)
    L.check("Ctrl+Z is Back inside the wizard, the file is not undone", Z.active() and Z.bend_index() == 0 and INFO["rig"] in bpy.data.objects, index=Z.bend_index() if Z.active() else None)
    yield from button("skip")
    L.check("Skip keeps the proposals and goes to Try it", Z.step() == "try", step=Z.step())
    yield from E.key('BACK_SPACE', 600, 300)
    L.check("Back from Try it: the last joint", Z.step() == "bend", step=Z.step(), index=Z.bend_index())
    yield from E.key('RET', 600, 300)
    yield from E.key('RET', 600, 300)
    L.check("attach step", Z.step() == "attach", step=Z.step())
    plug0, sock0 = Z.WZ["plug"], dict(Z.WZ["sock"])
    yield from E.click(where(1))
    L.check("a click moves where it attaches", Z.WZ["plug"] == 1, plug=Z.WZ["plug"], before=plug0)
    yield from E.click(where(0))
    L.check("and back", Z.WZ["plug"] == plug0, plug=Z.WZ["plug"])
    yield from E.click(where(1), shift=True)
    one = dict(Z.WZ["sock"])
    L.screenshot("1_attach_socket_added")
    L.check("Shift+click adds a socket", one != sock0, before=sock0, after=one)
    yield from E.click(where(1), shift=True)
    L.check("Shift+click again takes it off", dict(Z.WZ["sock"]) == sock0, after=dict(Z.WZ["sock"]))
    # --- Esc: into Asset Edit Mode with the answers
    yield from E.key('ESC', 600, 300)
    rig = bpy.data.objects[INFO["rig"]]
    c = C.read(rig)
    L.screenshot("2_after_esc")
    c = P.PE["c"] if P.active() else None          # a draft: written to the armature by Done or Save
    L.check("Esc leaves to Asset Edit Mode with the answers filled in", not Z.active() and P.active() and c is not None and len(P.view()["joints"]) == len(INFO["truth"]) and not rig.hide_get(),
            pe=P.active(), kind=c and c["kind"], hidden=rig.hide_get())
    with L.override():
        bpy.ops.bfa_rig.part_cancel()
    yield L.sleep(0.8)
    rig = bpy.data.objects[INFO["rig"]]
    L.check("Cancel: no asset left, the armature as before", not P.active() and C.read(rig) is None and restored(rig), pe=P.active(), pose_position=rig.data.pose_position)
    # --- leave by choosing another mode in the list
    yield from mode_menu(660)
    yield from card("arm")
    L.check("wizard again", Z.active() and Z.step() == "bend")
    yield from mode_menu(700, x=90)
    rig = bpy.data.objects[INFO["rig"]]
    L.screenshot("3_after_object_mode")
    L.check("Object Mode from the list ends the wizard cleanly (draft kept in Asset Edit Mode terms)", not Z.active() and not P.active() and not rig.hide_get() and rig.data.pose_position == 'POSE' and bpy.context.mode == 'OBJECT',
            wz=Z.active(), pe=P.active(), mode=bpy.context.mode, contract=C.read(rig) is not None)
    # --- the mode pie with the add-on on
    L.send('MOUSEMOVE', 'NOTHING', 600, 400); yield L.sleep(0.3)
    L.send('TAB', 'PRESS', 600, 400, ctrl=True); yield L.sleep(0.8)
    L.screenshot("4_mode_pie")
    L.send('TAB', 'RELEASE', 600, 400, ctrl=True); yield L.sleep(0.2)
    yield from E.key('ESC', 600, 400)
    # --- a narrow viewport (the 3D View split in two)
    with L.override():          # the draft the Object Mode step wrote: the wizard is asked for by name
        bpy.ops.bfa_rig.wizard_start()
    yield L.sleep(0.8)
    L.check("the wizard starts again from its operator", Z.active())
    with L.override():
        bpy.ops.screen.area_split(direction='VERTICAL', factor=0.5)
    yield L.sleep(1.0)
    for sc in (1.0, 1.25):
        bpy.context.preferences.view.ui_scale = sc
        for name, to in (("what", None), ("bend", "arm"), ("attach", None), ("name", None)):
            if to:
                with L.override():
                    bpy.ops.bfa_rig.wizard_template(template=to)
            elif name != "what":
                with L.override():
                    bpy.ops.bfa_rig.wizard_step(action='SKIP' if name == "attach" else 'NEXT')
                    if name == "attach":
                        bpy.ops.bfa_rig.wizard_step(action='NEXT')
            yield L.sleep(0.8)
            L.screenshot("5_narrow_%s_%s" % (str(sc).replace(".", "_"), name))
            L.log("NARROW", sc, name, Z.step())
        with L.override():
            bpy.ops.bfa_rig.wizard_step(action='BACK')
        Z.WZ.pop("template", None)
        Z.WZ["step"] = 0
    bpy.context.preferences.view.ui_scale = 1.0
    with L.override():
        bpy.ops.bfa_rig.wizard_leave()
    yield L.sleep(0.5)
    L.check("left at the end", not Z.active())


L.run(test, limit=170.0)
