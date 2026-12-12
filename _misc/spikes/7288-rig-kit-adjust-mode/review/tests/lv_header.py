# SPDX-License-Identifier: GPL-2.0-or-later
"""Review live HEADER (five-part light biped rig from the builder's blend/five_parts_light.blend, opened read-only): the header block of Adjust Rig at UI scale 1, 1.25
and 0.8, with the header flipped to the bottom, with the tool header hidden, in two 3D Views side by side (narrow), the 26 handle names, Edit Mode on the kit rig against
Edit Mode on a plain armature (what happens to pivot and snapping), and the block after Cancel. -- <backend> <tag>"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lv_lib as L
import bpy
from mathutils import Vector
A = L.A


def crop_note(name):
    L.screenshot(name)


def test():
    prefs = bpy.context.preferences
    rig = next(o for o in bpy.data.objects if o.type == 'ARMATURE' and o.data.get("bfa_rigging_kit"))
    body = bpy.data.objects.get("BIPED Light")
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    rig.select_set(True); bpy.context.view_layer.objects.active = rig
    yield from L.frame([body], 'FRONT', px=520, centre=(560, 400))
    with L.override():
        bpy.ops.bfa_rig.adjust_rig()
    yield L.sleep(0.6)
    L.check("Adjust Rig on the five-part rig", A.active() and A.ADJ["kind"] == "rig", parts=len(A.ADJ.get("parts", [])), anchors=len(A.ADJ.get("flat", [])))
    L.screenshot("00_adjust_rig_scale1")
    for sc in (1.25, 0.8):
        prefs.view.ui_scale = sc
        yield L.sleep(0.8)
        L.screenshot("01_scale_%s" % str(sc).replace(".", "_"))
    prefs.view.ui_scale = 1.0
    yield L.sleep(0.5)
    # header to the bottom
    w, a = L.area3d()
    with bpy.context.temp_override(window=w, area=a, region=L.region(a, 'HEADER'), screen=w.screen):
        bpy.ops.screen.region_flip()
    yield L.sleep(0.6)
    L.note("header_after_flip", {r.type: (r.x, r.y, r.width, r.height) for r in a.regions if r.type in ('HEADER', 'TOOL_HEADER')})
    L.screenshot("02_header_bottom")
    with bpy.context.temp_override(window=w, area=a, region=L.region(a, 'HEADER'), screen=w.screen):
        bpy.ops.screen.region_flip()
    yield L.sleep(0.4)
    sp = a.spaces.active
    th = sp.show_region_tool_header
    sp.show_region_tool_header = not th
    yield L.sleep(0.5)
    L.screenshot("03_tool_header_%s" % ("off" if th else "on"))
    sp.show_region_tool_header = th
    yield L.sleep(0.4)
    # Edit Mode on the kit rig, and on a plain armature for comparison (full-width header)
    with L.override():
        bpy.ops.bfa_rig.adjust_cancel()
    yield L.sleep(0.4)
    bpy.context.view_layer.objects.active = rig
    with L.override():
        bpy.ops.object.mode_set(mode='EDIT')
    yield L.sleep(0.8)
    L.screenshot("07_edit_mode_kit_rig")
    L.check("Edit Mode on the kit rig shows the block (not forced: no session)", AU_block() and not A.active(), mode=bpy.context.mode)
    with L.override():
        bpy.ops.object.mode_set(mode='OBJECT')
    arm = bpy.data.armatures.new("Plain"); po = bpy.data.objects.new("Plain armature", arm); bpy.context.scene.collection.objects.link(po)
    bpy.context.view_layer.objects.active = po
    with L.override():
        bpy.ops.object.mode_set(mode='EDIT')
    yield L.sleep(0.8)
    L.screenshot("08_edit_mode_plain_armature")
    with L.override():
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.context.view_layer.objects.active = rig
    with L.override():
        bpy.ops.bfa_rig.adjust_rig()
    yield L.sleep(0.5)
    # two 3D views side by side
    with L.override():
        bpy.ops.screen.area_split(direction='VERTICAL', factor=0.5)
    yield L.sleep(1.0)
    v3 = [x for x in L.win().screen.areas if x.type == 'VIEW_3D']
    L.note("views", [(x.x, x.width, L.region(x, 'HEADER').width) for x in v3])
    L.screenshot("04_two_views")
    # a handle grabbed in the second view
    for x in v3:
        x.spaces.active.show_region_ui = False
    yield L.sleep(0.6)
    if len(v3) == 2:
        from bpy_extras import view3d_utils
        a2 = v3[1]; r2 = L.region(a2, 'WINDOW')
        pi, n = next((i, nm) for i, nm in A.ADJ["flat"] if A.ADJ["parts"][i]["label"] == "Arm.L" and nm == "elbow")
        p0 = A.ADJ["parts"][pi]["pos"][n].copy()
        q = view3d_utils.location_3d_to_region_2d(r2, r2.data, p0)
        if q is not None:
            px = (r2.x + q.x, r2.y + q.y)
            n0 = len(A.ADJ.get("invokes", []))
            yield from L.mv(px); yield L.sleep(0.2)
            yield from L.button_drag('LEFTMOUSE', px, (px[0] + 10, px[1] + 6), steps=5)
            L.check("a handle can be grabbed in the second 3D View", len(A.ADJ.get("invokes", [])) == n0 + 1, invoked=len(A.ADJ.get("invokes", [])) - n0, px=px)
            A.ADJ["parts"][pi]["pos"][n] = p0; A.ADJ["parts"][pi]["moved"].discard(n); A.sync_part(A.ADJ["parts"][pi])
        else:
            L.check("the elbow handle is visible in the second 3D View", False)
    # narrow: split once more
    with bpy.context.temp_override(window=L.win(), area=v3[0], region=L.region(v3[0], 'WINDOW'), screen=L.win().screen):
        bpy.ops.screen.area_split(direction='VERTICAL', factor=0.5)
    yield L.sleep(1.0)
    L.note("views_narrow", [(x.x, x.width, L.region(x, 'HEADER').width) for x in L.win().screen.areas if x.type == 'VIEW_3D'])
    L.screenshot("05_three_views_narrow")
    with L.override():
        bpy.ops.bfa_rig.adjust_cancel()
    yield L.sleep(0.5)
    L.screenshot("06_after_cancel")


def AU_block():
    try:
        with L.override('HEADER'):
            return L.AU.block_wanted(bpy.context)
    except Exception:
        return None


L.run(test)
