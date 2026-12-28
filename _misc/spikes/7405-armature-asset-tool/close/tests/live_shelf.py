# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: the asset shelf in Armature Edit Mode under other tools: the first drag switches to Build Rig from Assets and lands. From Select Box, Move and Make Armature Asset.
The launcher's start: Object Mode, Add menu by clicks. run_live.ps1 -Script live_shelf.py -Tag shelf -Blend blend/body3d.blend"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L
import live_e as E
import bpy
from mathutils import Vector
from bfa_rigging import drop, adjust as A, tool, overlay, wizard
import live_t_common as T


def words():
    return dict(tool=tool._tool_idname(bpy.context.workspace), parts=[p["label"] for p in A.parts()], shelf=L.region(L.area3d()[1], 'ASSET_SHELF').height)


def pick(name):
    with L.override():
        bpy.ops.wm.tool_set_by_id(name=name)


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    body = max(ms, key=lambda o: len(o.data.vertices)); body.location.x = 0.0
    yield from L.frame_on(ms, height_px=470, centre_px=(520, 370))
    bpy.context.scene.cursor.location = (0, 0, 0)
    yield from E.add_armature_assets()
    yield L.sleep(1.5)
    yield from L.frame_on(ms, height_px=470, centre_px=(520, 370))
    pick("builtin.select_box")
    yield L.sleep(0.8)
    L.check("Select Box active: the shelf stays in Edit Mode", words()["shelf"] > 40 and words()["tool"] == "builtin.select_box", **words())
    mw = body.matrix_world
    H = body.dimensions.z
    at = dict(armL=Vector((0.27 * H, 0, 0.80 * H)), armR=Vector((-0.27 * H, 0, 0.80 * H)), legL=Vector((0.06 * H, 0, 0.30 * H)))
    V = [mw @ v.co for v in body.data.vertices]
    for k, p in at.items():          # the middle of the limb there
        if k.startswith("arm"):
            s = [v for v in V if abs(v.x - p.x) < 0.015 * H]
            at[k] = Vector((p.x, (min(v.y for v in s) + max(v.y for v in s)) / 2, (min(v.z for v in s) + max(v.z for v in s)) / 2))
    yield from T.drop_tile("arm", T.rpos(at["armL"]))
    L.check("first drag from Select Box: build tool, the asset waits", words()["tool"] == tool.TOOL_ID and len(A.parts()) == 1, **words())
    L.screenshot("from_select")
    pick("builtin.move")
    yield L.sleep(0.8)
    yield from T.drop_tile("arm", T.rpos(at["armR"]))
    L.check("drag from Move: build tool, both wait", words()["tool"] == tool.TOOL_ID and len(A.parts()) == 2, **words())
    # from the make tool with a step open
    with L.override():
        bpy.ops.bfa_rig.adjust_cancel()
    pick(tool.MAKE_ID)
    yield L.sleep(0.8)
    L.check("Make tool: the shelf stays", words()["shelf"] > 40 and words()["tool"] == tool.MAKE_ID, **words())
    rig = bpy.context.edit_object
    with L.override():
        bpy.ops.armature.select_all(action='SELECT')
        bpy.ops.bfa_rig.make_asset()
    yield L.sleep(0.8)
    L.check("the guided steps run", wizard.active() and tool.wizard_on(bpy.context), step=wizard.active() and wizard.step())
    yield from T.drop_tile("leg", T.rpos(at["legL"]))
    L.check("drag while steps are open: build tool, the asset waits, the steps are kept", words()["tool"] == tool.TOOL_ID and [p["label"] for p in A.parts()] == ["Leg.L"] and wizard.active(), wizard=wizard.active(), **words())
    pick(tool.MAKE_ID)
    yield L.sleep(0.8)
    h = overlay.HINT.get(L.region(L.area3d()[1], 'WINDOW').as_pointer())
    L.check("back in the Make tool its guide says the steps were kept", h is not None and "kept" in h["title"], title=h and h["title"])
    L.screenshot("make_back")


L.run(test)
