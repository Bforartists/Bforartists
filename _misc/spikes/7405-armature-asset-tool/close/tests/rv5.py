# SPDX-License-Identifier: GPL-2.0-or-later
"""Review 5: the tool shelf tab at several widths beside a stock panel; the tooltip of the button and the tool; tool survives a mode change; multi-object Edit Mode; own bone shapes and axes come back; file load."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *


def test():
    yield from start(height=420, centre=(560, 470))
    P = pts(body_obj())
    w, a = L.area3d()
    yield from drop_tile("arm", rpos(P["arm"]))
    r = L.region(a, 'TOOLS')
    def wide(dx):
        w0 = r.width
        for off in (0, -1, -3, 2, -5, 4, -8):
            x = r.x + r.width + off; y = r.y + 60
            L.send('MOUSEMOVE', 'NOTHING', x + 40, y); yield L.sleep(0.1)
            L.send('MOUSEMOVE', 'NOTHING', x + 1, y); yield L.sleep(0.1)
            L.send('MOUSEMOVE', 'NOTHING', x, y); yield L.sleep(0.25)
            L.send('LEFTMOUSE', 'PRESS', x, y); yield L.sleep(0.1)
            for i in range(1, 9):
                L.send('MOUSEMOVE', 'NOTHING', int(x + dx * i / 8), y); yield L.sleep(0.04)
            L.send('LEFTMOUSE', 'RELEASE', int(x + dx), y); yield L.sleep(0.5)
            if r.width != w0:
                break
        L.log("width", w0, "->", r.width, "offset", off)
    for step, dx in (("a", 0), ("b", 60), ("c", 90), ("d", -110), ("e", -40)):
        if dx:
            yield from wide(dx)
        for t in ("Rig", "Armature"):
            r.active_panel_category = t; r.tag_redraw(); yield L.sleep(0.6)
            L.screenshot("shelf_%s_%s" % (step, t))
    r.active_panel_category = "Tools"
    # tooltips
    L.send('MOUSEMOVE', 'NOTHING', 131, 720); yield L.sleep(0.3)
    L.send('MOUSEMOVE', 'NOTHING', 133, 733); yield L.sleep(2.0)
    L.screenshot("tip_button")
    # mode change and back
    A.ADJ and L.log("waiting", len(A.pending()))
    mode('OBJECT'); yield L.sleep(0.8)
    L.check("Object Mode, work kept", bpy.context.mode == 'OBJECT' and len(A.pending()) == 1, mode=bpy.context.mode, n=len(A.pending()))
    L.screenshot("tab_object")
    mode('EDIT'); yield L.sleep(0.8)
    L.check("Edit Mode back, tool and work there", tool.tool_on(bpy.context) and len(A.pending()) == 1, mode=bpy.context.mode)
    yield from E.key('ESC', 560, 300)
    # multi-object edit mode
    with over():
        bpy.ops.object.mode_set(mode='OBJECT')
        first = bpy.context.object
        arm = bpy.data.armatures.new("Second"); ob = bpy.data.objects.new("Second", arm); bpy.context.scene.collection.objects.link(ob); ob.location.x = 1.5
        first.select_set(True); ob.select_set(True); bpy.context.view_layer.objects.active = first
        bpy.ops.object.mode_set(mode='EDIT')
        arm.edit_bones.new("own").tail = (0, 0, 0.5)
    yield L.sleep(0.8)
    L.screenshot("multi")
    yield from drop_tile("arm", rpos(P["arm"]))
    yield from E.key('RET', 800, 300); yield L.sleep(1.5)
    yield from back()
    L.check("two armatures in Edit Mode: both stay after Build", sorted(o.name for o in bpy.context.objects_in_mode) == ["Armature", "Second"] and len(ob.data.edit_bones) == 1, mode=[o.name for o in bpy.context.objects_in_mode])
    yield from E.key('Z', 800, 300, ctrl=True); yield L.sleep(1.2)
    L.check("and after Ctrl+Z", sorted(o.name for o in bpy.context.objects_in_mode) == ["Armature", "Second"], mode=[o.name for o in bpy.context.objects_in_mode], bones=[len(o.data.edit_bones) for o in bpy.context.objects_in_mode])
    rig = bpy.context.edit_object; rig.data.show_axes = True
    # file opened while the tool is on; the file saved with it on
    p = os.path.join(L.W, "tmp", "rv5.blend")
    with over():
        bpy.ops.wm.save_as_mainfile(filepath=p)
    yield L.sleep(0.6)
    yield from drop_tile("arm", rpos(P["arm"]))
    L.check("a waiting asset marks the file as changed", bpy.data.is_dirty, dirty=bpy.data.is_dirty, waiting=len(A.pending()))
    with over():
        bpy.ops.wm.open_mainfile(filepath=p)
    yield L.sleep(2.0)
    L.log("after open", bpy.context.mode, tool.tool_on(bpy.context), views())
    with over():
        if bpy.context.mode != 'EDIT_ARMATURE': bpy.ops.object.mode_set(mode='EDIT')
        if not tool.tool_on(bpy.context): bpy.ops.bfa_rig.tool_toggle()
    yield L.sleep(0.6)
    with over():
        bpy.ops.bfa_rig.tool_toggle()
    yield L.sleep(0.6)
    L.check("tool left after a file load: bones shown, axes kept", all(v[2] for v in views()) and bpy.context.edit_object.data.show_axes, v=views())
    import bfa_rigging
    for _ in range(2):
        bfa_rigging.unregister(); yield L.sleep(0.4); bfa_rigging.register(); yield L.sleep(0.4)
    L.check("switched off and on twice", True)


L.run(test)
