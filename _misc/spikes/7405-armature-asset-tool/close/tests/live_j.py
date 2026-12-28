# SPDX-License-Identifier: GPL-2.0-or-later
"""The points of the join round in a real window: binding by default, the Rig tab and status hints, the Bones switch left alone, Esc, Cancel All asks, quit asks, save and
open keep what waits, Ctrl+Z of a Build brings the handles back, Go to the armature, Remove leaves nothing. run_t.ps1 -Script live_j.py -Tag j -Blend blend/body3d.blend"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "live_t.py")).read().split("def test():")[0])


def scene_state():
    return (sorted(o.name for o in bpy.data.objects), sorted((o.name, tuple(g.name for g in o.vertex_groups), tuple(m.type for m in o.modifiers), o.parent.name if o.parent else None)
            for o in bpy.data.objects if o.type == 'MESH'), sorted(c.name for c in bpy.data.collections))


def waiting():
    return sorted((p["label"], tuple(round(x, 4) for n in p["joint_names"] for x in p["pos"][n])) for p in A.pending_new())


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    body = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))
    body_name = body.name
    yield from L.frame_on([body], height_px=420, centre_px=(520, 470))
    P = body_points(body)
    bpy.context.scene.cursor.location = (body.matrix_world.translation.x, 0.0, 0.0)
    yield from E.add_armature_assets()
    yield L.sleep(1.5)
    rig = bpy.context.edit_object
    w, a = L.area3d()
    yield from L.frame_on([body], height_px=420, centre_px=(520, 480))
    region_ui = L.region(a, 'UI')
    L.check("sidebar open on the Rig tab", a.spaces.active.show_region_ui and getattr(region_ui, "active_panel_category", "") == "Rig",
            tab=getattr(region_ui, "active_panel_category", None))
    L.check("Bones switch untouched", a.spaces.active.overlay.show_bones)
    yield from drop_tile("arm", rpos(P["arm"]))
    yield from drop_tile("leg", rpos(P["leg"]))
    L.check("two wait, bound by default", len(A.pending_new()) == 2 and all(p["skin"] for p in A.pending_new()), skin=[p.get("skin") for p in A.parts()])
    L.check("the file counts as changed", bpy.data.is_dirty)
    # move a handle, so that there is work of the artist's own
    leg = A.current()
    p0 = handle(leg["uid"], leg["joint_names"][1])
    yield from drag(p0, (p0[0] + 25, p0[1]))
    w0 = waiting()
    yield from E.key('ESC', 700, 300)
    yield from E.key('ESC', 700, 300)
    L.check("Esc twice: nothing dropped", waiting() == w0, n=len(A.pending_new()))
    at = button_at("Cancel All")
    L.send('MOUSEMOVE', 'NOTHING', *at)
    yield L.sleep(0.8)
    L.log("Cancel All at", at, "hovered", button_at("Cancel All"))
    L.check("the button stays under the mouse", button_at("Cancel All") == at)
    yield from E.click(at, settle=1.0)
    L.screenshot("01_cancel_all_asks")
    L.check("Cancel All asks: nothing gone yet", waiting() == w0, n=len(A.pending_new()))
    yield from E.key('ESC', 700, 300)
    L.check("answered with Esc: kept", waiting() == w0)
    yield from E.click(button_at("Cancel All"), settle=1.0)
    yield from E.key('RET', 700, 300)
    yield L.sleep(1.0)
    L.check("confirmed: gone", not A.pending_new(), n=len(A.pending_new()))
    yield from E.key('Z', 700, 300, ctrl=True)
    yield L.sleep(1.0)
    L.check("Ctrl+Z: back with their handles", waiting() == w0, n=len(A.pending_new()))
    # quit asks
    L.send('MOUSEMOVE', 'NOTHING', 700, 300)
    yield L.sleep(0.3)
    with L.override():
        r = bpy.ops.wm.quit_blender('INVOKE_DEFAULT')          # the File > Quit entry
    yield L.sleep(1.5)
    L.screenshot("02_quit_asks")
    L.check("quit: still here (asked)", True, ret=list(r))
    yield from E.key('ESC', 700, 300)
    yield L.sleep(0.8)
    L.check("after answering Esc nothing is lost", waiting() == w0)
    path = os.path.join(L.W, "tmp", "live_j.blend")
    with L.override():
        bpy.ops.wm.save_as_mainfile(filepath=path, copy=False)
    yield L.sleep(1.0)
    L.check("saved: not changed any more", not bpy.data.is_dirty, dirty=bpy.data.is_dirty)
    with L.override():
        bpy.ops.wm.open_mainfile(filepath=path)
    yield L.sleep(3.0)
    L.screenshot("03_opened")
    L.check("opened: the waiting assets are there, handles where they were", waiting() == w0 and tool.tool_on(bpy.context), n=len(A.pending_new()), mode=bpy.context.mode)
    rig_name = bpy.context.edit_object.name
    before = scene_state()
    yield from E.key('RET', 700, 300)
    yield L.sleep(2.5)
    body = bpy.data.objects[body_name]
    L.check("Build binds the mesh", any(m.type == 'ARMATURE' for m in body.modifiers) and len(body.vertex_groups) > 0, mods=[m.type for m in body.modifiers], groups=len(body.vertex_groups))
    L.screenshot("04_built")
    yield from E.key('Z', 700, 300, ctrl=True)
    yield L.sleep(2.0)
    L.check("Ctrl+Z of Build: waiting again with the handles", waiting() == w0 and scene_state() == before, n=len(A.pending_new()), same_scene=scene_state() == before)
    L.screenshot("05_after_undo")
    # another armature while these wait
    with L.override():
        bpy.ops.object.mode_set(mode='OBJECT')
        bpy.ops.object.armature_add(location=(2.0, 0.0, 0.0))
        bpy.ops.object.mode_set(mode='EDIT')
    yield L.sleep(1.5)
    h = hint_now()
    L.screenshot("06_other_armature")
    L.check("other armature: Go to and Cancel offered", h is not None and h["buttons"] and h["buttons"][0].startswith("Go to"), buttons=h and h["buttons"], title=h and h["title"])
    if h and h["buttons"]:
        yield from E.click(button_at(h["buttons"][0]), settle=1.5)
    L.check("Go to: back, still waiting", bpy.context.edit_object is not None and bpy.context.edit_object.name == rig_name and len(A.pending_new()) == 2,
            ob=bpy.context.edit_object and bpy.context.edit_object.name, n=len(A.pending_new()))
    # Remove leaves nothing
    yield from E.key('RET', 700, 300)
    yield L.sleep(2.5)
    yield from back()
    for _n in range(3):
        if not A.parts():
            break
        yield from E.key('X', 700, 300)
        yield L.sleep(2.0)
    body = bpy.data.objects[body_name]
    after = scene_state()
    meshes = lambda s: [m for m in s[1] if m[0] == body_name]
    L.check("Remove of every asset: mesh, parents, groups, modifiers and collections as before", not A.parts() and meshes(after) == meshes(before) and after[2] == before[2],
            parts=len(A.parts()), before=meshes(before), after=meshes(after), colls=after[2])
    L.screenshot("07_removed")
    os.remove(path)


L.run(test, limit=170.0)
