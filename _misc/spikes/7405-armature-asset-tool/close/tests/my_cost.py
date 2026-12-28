# SPDX-License-Identifier: GPL-2.0-or-later
"""Review: what one redraw costs with one leg waiting, and which functions take it. Same script on the earlier, delivered and patched add-on"""
import sys, os, cProfile, pstats, io, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L, live_e as E, live_t_common as T
import bpy
from mathutils import Vector
from bfa_rigging import adjust as A, tool
def ms(n=40):
    with L.override():
        t = time.perf_counter()
        for _ in range(n):
            L.region(L.area3d()[1], 'WINDOW').tag_redraw(); bpy.ops.wm.redraw_timer(type='DRAW', iterations=1)
        return (time.perf_counter() - t) * 1000 / n
def test():
    yield L.sleep(1.0); yield from E.escape_splash()
    b = max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices)); b.location.x = 0.0; bpy.context.view_layer.update(); bpy.context.scene.cursor.location = (0, 0, 0); H = b.dimensions.z
    yield from L.frame_on([b], height_px=430, centre_px=(520, 460))
    with L.override(): bpy.ops.bfa_rig.armature_assets_add()
    yield L.sleep(1.2); yield from T.drop_tile("leg", T.rpos(Vector((0.06 * H, 0, 0.30 * H)))); yield L.sleep(1.0)
    ms(); on = sorted(ms() for _ in range(5))[2]
    pr = cProfile.Profile(); pr.enable(); ms(); pr.disable(); s = io.StringIO(); pstats.Stats(pr, stream=s).sort_stats("cumulative").print_stats(28)
    with L.override(): bpy.ops.wm.tool_set_by_id(name="builtin.select_box")
    yield L.sleep(0.8); ms(); off = sorted(ms() for _ in range(5))[2]
    L.check("cost", True, on=round(on, 2), off=round(off, 2)); L.log("\n".join(l[:150] for l in s.getvalue().split("\n") if "bfa_rigging" in l or "ncalls" in l))
L.run(test)
