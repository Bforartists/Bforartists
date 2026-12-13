# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""Fix round 8, item 11 (from the reviewer's s6): when does "Tool 'builtin.layer_transform' not found for space 'IMAGE_EDITOR'" appear? activate_by_id is wrapped (test
instrumentation only) to log every failed activation with the context area and image. Actions: workspace switch and back,
object mode change in the 3D View, a second Image Editor with a plain image, file save + reload (persistent timer)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gui_common
gui_common.TMP = os.environ.get("BFA_TEST_OUT", r"D:\bfa_wt\paint-spike\tmp_fix8\out")
from ui_common import *      # noqa
import bl_ui.space_toolsystem_common as tsc

T = Test("v8_tool_msg")
FAILS = []
_orig = tsc.activate_by_id


def _wrapped(context, space_type, idname, *a, **kw):
    r = _orig(context, space_type, idname, *a, **kw)
    if not r:
        area = getattr(context, "area", None)
        sd = getattr(context, "space_data", None)
        FAILS.append((idname, space_type, area.type if area else None,
                      getattr(getattr(sd, "image", None), "name", None), getattr(sd, "mode", None)))
    return r


tsc.activate_by_id = _wrapped


def tool_of(area):
    with bpy.context.temp_override(window=S["win"], area=area, region=next(r for r in area.regions if r.type == 'WINDOW')):
        from bl_ui.space_toolsystem_common import ToolSelectPanelHelper
        t = ToolSelectPanelHelper.tool_active_from_context(bpy.context, 'IMAGE_EDITOR')
        return t.idname if t else None


def gen():
    win, ie, v3 = yield from setup_ui_window(factor=0.5)
    TWO = os.environ.get("TWO", "1") == "1"      # the plain second editor is the case of fix round 8 item 11
    if TWO:
        v3.type = 'IMAGE_EDITOR'
        e2 = v3
        e2.spaces.active.mode = 'VIEW'
        e2.spaces.active.image = bpy.data.images.new("plain_b", 48, 48)
    sd = S["space"]
    sd.mode = 'VIEW'
    flat = bpy.data.images.new("lay", 64, 64)
    with ctx():
        bpy.ops.image.bfa_make_layered(image="lay")
    sd.image = flat
    yield 0.3
    with ctx():
        r = bpy.ops.wm.tool_set_by_id(name="builtin.layer_transform")
    yield 0.3
    T.log("set tool:", r, tool_of(ie), "fails so far", FAILS)
    marks = []

    def mark(label):
        marks.append((label, len(FAILS)))
        T.log("after %s: tool %s, failed activations %s" % (label, tool_of(ie), FAILS[marks[-2][1] if len(marks) > 1 else 0:]))

    mark("tool set")
    if TWO:
        r2 = next(r for r in e2.regions if r.type == 'WINDOW')
        with bpy.context.temp_override(window=win, area=e2, region=r2):
            bpy.ops.image.view_all()
            bpy.ops.image.new(name="made_in_plain", width=32, height=32)
        yield 0.6
        mark("image.new in the plain second editor")
        e2.spaces.active.mode = 'PAINT'
        yield 0.5
        e2.spaces.active.mode = 'VIEW'
        yield 0.5
        mark("mode change of the plain second editor")
        keypress('A', r2.x + 40, r2.y + 40) if 'keypress' in globals() else None
        yield 0.5
        mark("key A over the plain editor")
    # 1. workspace switch and back
    ws0 = win.workspace
    other = next(w for w in bpy.data.workspaces if w != ws0)
    win.workspace = other
    yield 0.6
    win.workspace = ws0
    yield 0.8
    ie = next(a for a in win.screen.areas if a.type == 'IMAGE_EDITOR')
    S.update(area=ie, region=next(r for r in ie.regions if r.type == 'WINDOW'), space=ie.spaces.active)
    mark("workspace switch and back")
    # 2. object mode change from the 3D View
    v3 = next((a for a in win.screen.areas if a.type == 'VIEW_3D'), None)
    ob = next((o for o in bpy.data.objects if o.type == 'MESH'), None)
    if ob and v3:
        bpy.context.view_layer.objects.active = ob
        with bpy.context.temp_override(window=win, area=v3, region=next(r for r in v3.regions if r.type == 'WINDOW')):
            bpy.ops.object.mode_set(mode='EDIT')
        yield 0.5
        with bpy.context.temp_override(window=win, area=v3, region=next(r for r in v3.regions if r.type == 'WINDOW')):
            bpy.ops.object.mode_set(mode='OBJECT')
        yield 0.5
    mark("object Edit / Object mode in the 3D View")
    # 3. Image Editor mode change Paint and back
    S["space"].mode = 'PAINT'
    yield 0.5
    S["space"].mode = 'VIEW'
    yield 0.5
    mark("Image Editor mode Paint and back")
    # 4. the editor shows a plain image, then the layered one again
    plain = bpy.data.images.new("plain", 32, 32)
    S["space"].image = plain
    yield 0.5
    mark("plain image shown")
    S["space"].image = flat
    yield 0.5
    mark("layered image shown again")
    # 5. undo of something in the 3D view
    with ctx():
        bpy.ops.ed.undo_push(message="m")
    yield 0.2
    with ctx():
        bpy.ops.ed.undo()
    yield 0.5
    mark("undo")
    T.log("ALL failed activations:", FAILS)
    T.check("no failed activation of the layer tools during ordinary actions (the status message is not shown)", not FAILS, FAILS)
    ie = next(a for a in win.screen.areas if a.type == 'IMAGE_EDITOR' and getattr(a.spaces.active, "image", None) is not None and a.spaces.active.image.name == "lay")
    T.check("the layered editor keeps the layer tool", tool_of(ie) == "builtin.layer_transform", tool_of(ie))


run_gen(T, gen)
