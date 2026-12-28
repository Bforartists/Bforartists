# SPDX-License-Identifier: GPL-2.0-or-later
"""Review 4: pictures of every place the tool shows itself."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *


def tab(typ, name):
    w, a = L.area3d(); r = L.region(a, typ)
    try:
        r.active_panel_category = name
    except Exception as ex:
        L.log("tab", typ, name, ex)
    for q in a.regions:
        q.tag_redraw()


def edge(typ, dx):
    w, a = L.area3d(); r = L.region(a, typ)
    x = r.x + r.width + 1 if typ == 'TOOLS' else r.x - 1
    y = r.y + r.height // 3
    L.send('MOUSEMOVE', 'NOTHING', x - 3, y); yield L.sleep(0.15)
    L.send('MOUSEMOVE', 'NOTHING', x, y); yield L.sleep(0.25)
    L.send('LEFTMOUSE', 'PRESS', x, y); yield L.sleep(0.15)
    for i in range(1, 7):
        L.send('MOUSEMOVE', 'NOTHING', int(x + dx * i / 6), y); yield L.sleep(0.05)
    L.send('LEFTMOUSE', 'RELEASE', int(x + dx), y); yield L.sleep(0.6)
    L.log("width", typ, r.width)


def pop(kind, name):
    with over():
        getattr(bpy.ops.wm, "call_" + kind)('INVOKE_DEFAULT', name=name)


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    b = body_obj(); b.location.x -= pts(b)["cx"]; bpy.context.view_layer.update(); P = pts(b)
    yield from L.frame_on([b], height_px=440, centre_px=(560, 380))
    w, a = L.area3d(); a.spaces.active.show_region_ui = True
    tab('UI', "Rig"); yield L.sleep(0.6)
    L.screenshot("00_object_sidebar")
    with over():
        bpy.ops.bfa_rig.armature_assets_add(); bpy.ops.ed.undo_push(message="Add")
    tab('UI', "Rig"); tab('TOOLS', "Rig")
    yield L.sleep(1.0)
    L.screenshot("01_rig_tabs_empty")
    yield from drop_tile("arm", rpos(P["arm"]))
    L.screenshot("02_rig_tabs_arm")
    for i, dx in enumerate((70, 120, -230)):
        yield from edge('TOOLS', dx)
        L.screenshot("03_shelf_%d" % i)
    yield from edge('TOOLS', 90)
    L.send('MOUSEMOVE', 'NOTHING', 520, 420); yield L.sleep(0.2)
    pop("menu", "BFA_RIG_MT_armature_asset"); yield L.sleep(0.8); L.screenshot("04_menu"); yield from E.key('ESC', 40, 400)
    L.send('MOUSEMOVE', 'NOTHING', 520, 420); yield L.sleep(0.2)
    pop("panel", "VIEW3D_PT_tools_armatureedit_options"); yield L.sleep(0.8); L.screenshot("05_options"); yield from E.key('ESC', 40, 400)
    L.send('MOUSEMOVE', 'NOTHING', 520, 420); yield L.sleep(0.2)
    pop("panel", "VIEW3D_PT_overlay"); yield L.sleep(0.8); L.screenshot("06_overlays"); yield from E.key('ESC', 40, 400)
    # other looks
    sp = L.area3d()[1].spaces.active
    b.data.materials.clear(); m = bpy.data.materials.new("dark"); m.diffuse_color = (0.02, 0.02, 0.025, 1); b.data.materials.append(m)
    sp.shading.color_type = 'MATERIAL'; yield L.sleep(0.6); L.screenshot("07_dark_body")
    m.diffuse_color = (1, 1, 1, 1); yield L.sleep(0.6); L.screenshot("08_light_body")
    sp.shading.show_xray = True; yield L.sleep(0.6); L.screenshot("09_xray"); sp.shading.show_xray = False
    sp.shading.type = 'MATERIAL'; yield L.sleep(3.0); L.screenshot("10_material"); sp.shading.type = 'SOLID'
    # header at the bottom
    with over('HEADER'):
        bpy.ops.screen.region_flip()
    yield L.sleep(0.8); L.screenshot("11_header_bottom")
    with over('HEADER'):
        bpy.ops.screen.region_flip()
    yield L.sleep(0.6)
    bpy.context.preferences.view.ui_scale = 1.25; yield L.sleep(1.2); L.screenshot("12_scale125")
    bpy.context.preferences.view.ui_scale = 1.0; yield L.sleep(0.8)
    # build, then tool off
    yield from E.key('RET', 800, 300); yield L.sleep(1.5)
    L.screenshot("13_built")
    yield from back()
    sp.show_region_tool_header = False; sp.show_region_ui = False; sp.show_region_toolbar = False; yield L.sleep(0.8)
    L.screenshot("14_all_hidden")
    sp.show_region_tool_header = True; sp.show_region_ui = True; sp.show_region_toolbar = True
    with over():
        bpy.ops.bfa_rig.tool_toggle()
    yield L.sleep(0.8); L.screenshot("15_tool_off")
    # the picture in a scene that renders video: drawn as a square across the view and the sidebar, letting go takes it
    im = bpy.context.scene.render.image_settings; im.media_type = 'VIDEO'
    with over():          # BFA #7405: the capture belongs to Make Armature Asset
        bpy.ops.wm.tool_set_by_id(name=tool.MAKE_ID)
    yield L.sleep(0.8)
    with over():          # the picture has a place in the guided steps only: start them
        bpy.ops.armature.select_all(action='SELECT')
        bpy.ops.bfa_rig.make_asset()
    yield L.sleep(0.8)
    yield from capture_square((760, 500), (1000, 300), "16_capture_drawn")
    from bfa_rigging import picture
    path = picture.PICKED["path"]
    ok = bool(path) and os.path.isfile(path)
    size = None
    if ok:
        img = bpy.data.images.load(path, check_existing=False); size = tuple(img.size); bpy.data.images.remove(img)
    L.check("capture by a drawn square, in a video scene", size == (256, 256) and im.media_type == 'VIDEO' and not picture.CAPTURE["handles"], size=size, media=im.media_type)


def capture_square(a, b, shot):
    with over():
        bpy.ops.bfa_rig.picture_capture('INVOKE_DEFAULT')
    yield L.sleep(0.4)
    L.send('MOUSEMOVE', 'NOTHING', *a); yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'PRESS', *a); yield L.sleep(0.1)
    for i in range(1, 6):
        L.send('MOUSEMOVE', 'NOTHING', int(a[0] + (b[0] - a[0]) * i / 5), int(a[1] + (b[1] - a[1]) * i / 5)); yield L.sleep(0.05)
    L.send('LEFTMOUSE', 'RELEASE', *b); yield L.sleep(1.5)          # BFA #7405: taken on release
    L.screenshot(shot)


L.run(test)
