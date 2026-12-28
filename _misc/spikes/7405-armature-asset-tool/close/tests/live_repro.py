# SPDX-License-Identifier: GPL-2.0-or-later
"""Reproduces the reported points in a session started as the launcher starts it: Object Mode, no tool picked. Then the Add menu by clicks and drags from the shelf.
run_live.ps1 -Script live_repro.py -Tag repro -Blend blend/body3d.blend   (flat: -Blend blend/simple/flat_image.blend -Extra flat)"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L
import live_e as E
import bpy
from mathutils import Vector
import numpy as np
from bfa_rigging import drop, adjust as A, tool, overlay
import live_t_common as T

FLAT = "flat" in L.ARGS


def body_pts():
    ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    body = max(ms, key=lambda o: len(o.data.vertices))
    mw = body.matrix_world
    V = np.array([tuple(mw @ v.co) for v in body.data.vertices]); lo, hi = V.min(0), V.max(0); H = hi[2] - lo[2]; cx = (lo[0] + hi[0]) / 2
    def at(x):
        s = V[np.abs(V[:, 0] - x) < 0.015 * H]
        return Vector((x, float((s[:, 1].min() + s[:, 1].max()) / 2), float((s[:, 2].min() + s[:, 2].max()) / 2)))
    return dict(armL=at(cx + 0.27 * H), armR=at(cx - 0.27 * H), legL=Vector((cx + 0.06 * H, 0, lo[2] + 0.30 * H)), legR=Vector((cx - 0.06 * H, 0, lo[2] + 0.30 * H)))


def state_words():
    return dict(mode=bpy.context.mode, tool=tool._tool_idname(bpy.context.workspace), parts=[p["label"] for p in A.parts()], shelf=L.region(L.area3d()[1], 'ASSET_SHELF').height)


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    if not FLAT:
        body = max(ms, key=lambda o: len(o.data.vertices)); body.location.x = 0.0
    yield from L.frame_on(ms, height_px=500, centre_px=(520, 420))
    bpy.context.scene.cursor.location = (0, 0, 0)
    yield from E.add_armature_assets()
    yield L.sleep(1.5)
    yield from L.frame_on(ms, height_px=500, centre_px=(520, 420))
    L.log("after add", state_words())
    if FLAT:
        import json
        J = json.load(open(os.path.join(L.W, "blend", "simple", "flat_image.json")))["joints"]
        def mid(limb):
            tr = [Vector(v) for v in J[limb].values()]
            return tr[0].lerp(tr[1], 0.6)
        seq = [("arm", mid("arm.L")), ("leg", mid("leg.L"))]
    else:
        P = body_pts()
        seq = [("arm", P["armL"]), ("arm", P["armR"]), ("leg", P["legL"]), ("leg", P["legR"])]
    if FLAT:
        bpy.context.edit_object.data.use_mirror_x = True
    for i, (part, at) in enumerate(seq):
        yield from T.drop_tile(part, T.rpos(at))
        L.log("drop %d %s" % (i, part), state_words(), drop.INVOKES[-1:])
        L.screenshot("drop%d" % i)
    L.check("four limbs can wait", len(A.pending_new()) >= (4 if not FLAT else 4), **state_words())
    if FLAT:
        L.log("parent flags", [(p["label"], p.get("parent")) for p in A.parts()])
        yield from E.key('RET', 500, 420)
        yield L.sleep(2.0)
        rig = bpy.context.edit_object
        L.log("after build", state_words(), bpy.context.window_manager.operators[-3:] and [o.bl_idname for o in bpy.context.window_manager.operators][-3:])
        L.log("parented", sorted((o.name, o.parent.name if o.parent else None, o.parent_type, o.parent_bone) for o in bpy.data.objects if o.type == 'MESH'))
        L.screenshot("built")
        return
    # another tool picked, then a drag from the shelf
    with L.override():
        bpy.ops.wm.tool_set_by_id(name="builtin.select_box")
    yield L.sleep(1.0)
    L.log("select tool", state_words())
    L.screenshot("select_tool_shelf")
    yield from T.drop_tile("spine", T.rpos(Vector((0, 0, 1.1))))
    L.log("spine dropped from another tool", state_words(), drop.INVOKES[-1:])
    L.screenshot("after_spine")
    yield from E.key('RET', 500, 420)
    yield L.sleep(3.0)
    L.log("after build", state_words())
    L.screenshot("built")


L.run(test)
