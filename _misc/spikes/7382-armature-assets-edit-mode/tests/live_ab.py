# SPDX-License-Identifier: GPL-2.0-or-later
"""B (live, #7382 fix round): the armature asset in an Asset Browser editor (library, thumbnail, tag, catalog) and what a drag from there into the 3D view does, in Object
Mode and in Armature Edit Mode, with the add-on on and off ("off": no add-on and the unchanged interface script). Records what happens; nothing is changed by it.
-- <backend> <tag, ends in _on or _off> <library folder> [tile:x:y]"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ADDON = not sys.argv[sys.argv.index("--") + 2].endswith("_off")
if ADDON:
    try:
        import live_boot
    except BaseException:
        import traceback; traceback.print_exc(); os._exit(1)
sys.dont_write_bytecode = True
import live_lib as L
import live_e as E
import bpy

LIB = L.ARGS[2]
POS = {a.split(":")[0]: (int(a.split(":")[1]), int(a.split(":")[2])) for a in L.ARGS[3:]}


def snapshot():
    ctx = bpy.context
    obj = L.win().view_layer.objects.active
    d = dict(mode=obj.mode if obj else 'OBJECT', objects=sorted(o.name for o in bpy.data.objects), armatures={a.name: len(a.bones) for a in bpy.data.armatures})
    if d["mode"] == 'EDIT' and obj.type == 'ARMATURE':
        d["edit_bones"] = len(obj.data.edit_bones)
    return d


def drag(tag, p0, p1):
    """the Asset Browser's own drag, by small moves; a screenshot while hovering over the view shows the tooltip"""
    L.send('MOUSEMOVE', 'NOTHING', *p0)
    yield L.sleep(0.4)
    L.send('LEFTMOUSE', 'PRESS', *p0)
    yield L.sleep(0.3)
    for i in range(1, 6):
        L.send('MOUSEMOVE', 'NOTHING', p0[0] + i * 6, p0[1] + i * 8)
        yield L.sleep(0.1)
    for k in range(1, 13):
        L.send('MOUSEMOVE', 'NOTHING', *L.lerp((p0[0] + 30, p0[1] + 40), p1, k / 12))
        yield L.sleep(0.08)
    yield L.sleep(0.8)
    L.screenshot(tag + "_hover")
    L.send('LEFTMOUSE', 'RELEASE', *p1)
    yield L.sleep(2.0)
    L.screenshot(tag + "_dropped")


def test():
    yield L.sleep(1.5)
    yield from E.escape_splash()
    libs = bpy.context.preferences.filepaths.asset_libraries
    for i in range(len(libs) - 1, -1, -1):
        if libs[i].name == "My Assets":
            libs.remove(libs[i])
    libs.new(name="My Assets", directory=LIB)
    w, a3 = L.area3d()
    with L.override():
        bpy.ops.screen.area_split(direction='HORIZONTAL', factor=0.42)
    low = min((a for a in w.screen.areas if a.type == 'VIEW_3D'), key=lambda a: a.y)
    low.ui_type = 'ASSETS'
    yield L.sleep(1.0)
    ab = next(a for a in w.screen.areas if a.ui_type == 'ASSETS')
    ab.spaces.active.params.asset_library_reference = 'My Assets'
    ab.spaces.active.show_region_tool_props = True
    yield L.sleep(3.0)
    L.screenshot("0_browser")
    if "tile" not in POS:
        return
    tile = POS["tile"]
    yield from E.click(tile, settle=2.0)          # select it: the sidebar shows preview and tags
    L.screenshot("1_browser_selected")
    with bpy.context.temp_override(window=w, area=ab, region=L.region(ab, 'WINDOW')):
        act = getattr(bpy.context, "asset", None)
        L.check("the Asset Browser lists the armature asset, with its tag", act is not None and "bfa_rig_part" in [t.name for t in act.metadata.tags],
                asset=act.name if act else None, tags=[t.name for t in act.metadata.tags] if act else None, catalog=act.metadata.catalog_id if act else None,
                library=ab.spaces.active.params.asset_library_reference)
    v = L.area3d()[1]
    drop = (v.x + v.width // 3, v.y + v.height // 2)
    before = snapshot()
    yield from drag("2_object_mode", tile, drop)
    after = snapshot()
    L.check("object mode: recorded", True, new_objects=sorted(set(after["objects"]) - set(before["objects"])), armatures=after["armatures"], mode=after["mode"],
            where=[list(round(c, 2) for c in o.location) for o in bpy.data.objects if o.name not in before["objects"] and o.type == 'ARMATURE'],
            in_scene=sorted(o.name for o in L.win().scene.objects if o.name not in before["objects"]),
            linked=sorted({(o.name, bool(o.library), bool(o.library and o.library.packed_file)) for o in bpy.data.objects if o.name not in before["objects"]}),
            import_method=libs["My Assets"].import_method)
    with L.override():
        bpy.ops.ed.undo()
    yield L.sleep(1.0)
    with L.override():
        for o in bpy.context.selected_objects:
            o.select_set(False)
        bpy.ops.object.armature_add()
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.ed.undo_push(message="edit")
    yield L.sleep(1.5)
    before = snapshot()
    yield from drag("3_edit_mode", tile, drop)
    after = snapshot()
    L.check("armature edit mode: recorded", True, new_objects=sorted(set(after["objects"]) - set(before["objects"])), edit_bones_before=before.get("edit_bones"),
            edit_bones_after=after.get("edit_bones"), mode=after["mode"], armatures=after["armatures"])


L.run(test, limit=150)
