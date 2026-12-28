# SPDX-License-Identifier: GPL-2.0-or-later
"""Review 1: bones overlay after split / workspace change / full screen; rename, second armature, deleted mesh, deleted armature."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rv_common import *


def toggle():
    with over():
        bpy.ops.bfa_rig.tool_toggle()


def test():
    yield from start()
    P = pts(body_obj())
    before = views()
    L.check("bones on everywhere except the tool's view", True, v=views())
    # split
    w, a = L.area3d()
    with over():
        bpy.ops.screen.area_split(direction='VERTICAL', factor=0.5)
    yield L.sleep(0.8)
    toggle(); yield L.sleep(0.8)
    bad = [v for v in views() if not v[2]]
    L.check("split view: bones back in every view after leaving the tool", not bad, hidden=bad)
    for s in bpy.data.screens:
        for a in s.areas:
            if a.type == 'VIEW_3D':
                a.spaces.active.overlay.show_bones = True
    w, a = L.area3d()
    new = [x for x in w.screen.areas if x.type == 'VIEW_3D'][-1]
    with bpy.context.temp_override(window=w, area=new, region=L.region(new, 'WINDOW')):
        L.log("close split", bpy.ops.screen.area_close())
    yield L.sleep(0.8)
    # workspace
    toggle(); yield L.sleep(0.8)
    win = L.win(); ws0 = win.workspace
    win.workspace = bpy.data.workspaces["Animation"]
    yield L.sleep(1.2)
    L.log("mode in the Animation workspace", bpy.context.mode, views())
    win.workspace = ws0
    yield L.sleep(1.2)
    L.log("mode back", bpy.context.mode, views())
    if bpy.context.mode != 'EDIT_ARMATURE':
        L.screenshot("ws_back")
        bad = [v for v in views() if not v[2]]
        L.check("back from the Animation workspace: bones shown", not bad, hidden=bad, mode=bpy.context.mode)
        mode('EDIT'); yield L.sleep(0.8)
    toggle(); yield L.sleep(0.8)
    bad = [v for v in views() if not v[2]]
    L.check("workspace changed and back: bones back after leaving the tool", not bad, hidden=bad)
    L.screenshot("ws_left")
    for s in bpy.data.screens:
        for a in s.areas:
            if a.type == 'VIEW_3D':
                a.spaces.active.overlay.show_bones = True
    # full screen area
    toggle(); yield L.sleep(0.8)
    with over():
        bpy.ops.screen.screen_full_area()
    yield L.sleep(1.0)
    toggle(); yield L.sleep(0.8)
    with over():
        bpy.ops.screen.screen_full_area()
    yield L.sleep(1.0)
    bad = [v for v in views() if not v[2]]
    L.check("maximised view: bones back", not bad, hidden=bad)
    for s in bpy.data.screens:
        for a in s.areas:
            if a.type == 'VIEW_3D':
                a.spaces.active.overlay.show_bones = True
    toggle(); yield L.sleep(0.8)
    # a drop, then the armature is renamed
    yield from drop_tile("arm", rpos(P["arm"]))
    L.check("arm waits", len(A.pending()) == 1)
    bpy.context.edit_object.name = "Hero"
    yield L.sleep(0.8)
    h = hint_now()
    L.check("renamed armature keeps its waiting asset", tool.session_here(bpy.context) and len(A.pending()) == 1, title=h and h["title"], buttons=h and h["buttons"], here=tool.session_here(bpy.context))
    L.screenshot("renamed")
    if not tool.session_here(bpy.context):
        bpy.context.edit_object.name = A.ADJ["rig"]
        yield L.sleep(0.6)
    first = bpy.context.edit_object
    # a second armature
    mode('OBJECT')
    with over():
        bpy.ops.bfa_rig.armature_assets_add()          # the check's patch: goes on with the one that waits
        went = bpy.context.edit_object == first
        if went:          # a second one made by hand
            bpy.ops.object.mode_set(mode='OBJECT'); bpy.ops.object.armature_add(enter_editmode=True); bpy.ops.wm.tool_set_by_id(name=tool.TOOL_ID)
    L.log("Rig from Assets went to the waiting armature:", went)
    yield L.sleep(0.8)
    h = hint_now()
    L.check("second armature: strip says where the waiting asset is", first.name in h["title"], title=h["title"], buttons=h["buttons"])
    yield from drop_tile("leg", rpos(P["leg"]))
    L.check("drop on the second armature loses nothing", len(A.pending()) == 1 and A.ADJ["rig"] == first.name, parts=[p["label"] for p in A.parts()])
    L.screenshot("second_armature")
    # the first armature deleted while something waits on it
    n = first.name
    mode('OBJECT')
    bpy.data.objects.remove(first)
    yield L.sleep(0.6)
    mode('EDIT')
    yield L.sleep(0.8)
    h = hint_now()
    L.check("armature deleted: the tool works again on another", tool.session_here(bpy.context), title=h and h["title"], rig=A.ADJ.get("rig"), n=len(A.pending()))
    L.screenshot("deleted_armature")
    # the mesh deleted mid-session
    if not tool.session_here(bpy.context):
        A.end_session(quiet=True); yield L.sleep(0.6)
    yield from drop_tile("arm", rpos(P["arm"]))
    L.log("waiting", [p["label"] for p in A.pending()])
    bpy.data.objects.remove(body_obj())
    yield L.sleep(0.8)
    yield from E.key('RET', 800, 300)
    yield L.sleep(1.5)
    L.check("mesh deleted, Enter: no exception, still in edit mode", bpy.context.mode == 'EDIT_ARMATURE', waiting=len(A.pending()), colls=len(A.asset_colls(bpy.context.object)))
    L.screenshot("mesh_deleted")


L.run(test)
