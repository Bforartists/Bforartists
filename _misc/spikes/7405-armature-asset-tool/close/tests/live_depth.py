# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: the guide lies on top of everything, and Mirror to Other Side from both sides. The model fills the view; handles lie under the guide. By pixels: the guide's inside looks
the same with the model, capsules and handles behind it as with them moved away. run_live.ps1 -Script live_depth.py -Tag depth -Blend blend/body3d.blend"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L
import live_e as E
import bpy
import numpy as np
from mathutils import Vector
from bfa_rigging import drop, adjust as A, tool, overlay, mirror
import live_t_common as T
from live_pix import grab, limb_point


def inside(region):
    """the middle of the guide without its rounded edge"""
    x0, y0, x1, y1 = overlay.HINT[region.as_pointer()]["rect"]
    return int(region.x + x0 + 16), int(region.y + y0 + 6), int(region.x + x1 - 16), int(region.y + y1 - 6)


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    body = max(ms, key=lambda o: len(o.data.vertices)); body.location.x = 0.0
    bpy.context.scene.cursor.location = (0, 0, 0)
    yield from E.add_armature_assets()
    yield L.sleep(1.5)
    yield from L.frame_on(ms, height_px=470, centre_px=(520, 370))
    H = body.dimensions.z
    rig = bpy.context.edit_object
    rig.data.use_mirror_x = False
    for side, sign in (("+X", 1.0), ("-X", -1.0)):
        yield from T.drop_tile("leg", T.rpos(limb_point(body, sign * 0.06 * H, 0.30 * H)))
        n = len(A.parts())
        L.check("%s drop without X-Axis Mirror gives one leg" % side, n == 1, parts=[p["label"] for p in A.parts()])
        with L.override():
            poll = bpy.ops.bfa_rig.asset_mirror.poll()
            if poll:
                bpy.ops.bfa_rig.asset_mirror()
        yield L.sleep(0.6)
        ps = A.parts()
        L.check("%s: Mirror to Other Side gives the other leg, a pair" % side, poll and len(ps) == 2 and mirror.twin_of(ps[0]) is not None, parts=[p["label"] for p in ps])
        if len(ps) == 2:
            a, b = ps
            name = a["joint_names"][-1]
            off = (mirror.reflect(rig, a["pos"][name], 0.0) - b["pos"][name]).length
            L.check("%s: the two are mirrored positions" % side, off < 0.02 * H, off=off)
            with L.override():
                L.check("%s: with a pair the button is greyed" % side, not bpy.ops.bfa_rig.asset_mirror.poll())
        L.screenshot("mirrored%s" % ("p" if sign > 0 else "m"))
        if side == "+X":
            with L.override():
                bpy.ops.bfa_rig.adjust_cancel()
            yield L.sleep(0.8)
    # ---- on top: the model large, the legs' handles under the guide
    a3, reg = L.area3d()[1], L.region(L.area3d()[1], 'WINDOW')
    knee = rig.matrix_world @ A.parts()[0]["pos"][A.parts()[0]["joint_names"][1]]
    r = overlay.HINT[reg.as_pointer()]["rect"]
    yield from L.frame_on(ms, height_px=1100, centre_px=(reg.x + (r[0] + r[2]) / 2 - 40, reg.y + (r[1] + r[3]) / 2), focus=knee)
    L.send('MOUSEMOVE', 'NOTHING', reg.x + 120, reg.y + reg.height - 120)
    yield L.sleep(1.0)
    reg = L.region(L.area3d()[1], 'WINDOW')
    r = overlay.HINT[reg.as_pointer()]["rect"]
    under = [q for _u, _n, q in overlay.handle_points(reg, L.area3d()[1].spaces.active.region_3d) if r[0] < q[0] < r[2] and r[1] < q[1] < r[3]]
    L.check("handles lie behind the guide in this view", len(under) > 0, under=len(under), rect=r)
    x0, y0, x1, y1 = inside(reg)
    busy = grab()[y0:y1, x0:x1].copy()
    L.screenshot("on_top")
    body.hide_viewport = True
    moved = [(p, {k: v.copy() for k, v in p["pos"].items()}) for p in A.parts()]
    for p, pos in moved:
        for k in p["pos"]:
            p["pos"][k] = pos[k] + Vector((0, 0, 50.0))
    A._redraw()
    yield L.sleep(1.0)
    empty = grab()[y0:y1, x0:x1]
    diff = np.abs(busy - empty).max(axis=2)
    share = float((diff > 0.06).mean())
    L.check("the guide's inside is the same with model and handles behind it as without", share < 0.005, share=share, worst=float(diff.max()))
    for p, pos in moved:
        p["pos"].update(pos)
    body.hide_viewport = False
    A._redraw()
    yield L.sleep(0.8)
    # BFA #7405 (polish): a button takes the click; the rest of the guide passes it to the view (live_polish.py drags through it)
    before = {k: tuple(v) for p in A.parts() for k, v in p["pos"].items()}
    b = overlay.HIT[reg.as_pointer()][overlay.HINT[reg.as_pointer()]["buttons"].index("Remove")][:4]
    at = (int(reg.x + b[2] - 8), int(reg.y + (b[1] + b[3]) / 2))
    L.send('MOUSEMOVE', 'NOTHING', *at); yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'PRESS', *at); yield L.sleep(0.1)
    L.send('MOUSEMOVE', 'NOTHING', at[0] + 60, at[1] + 140); yield L.sleep(0.1)
    L.send('LEFTMOUSE', 'RELEASE', at[0] + 60, at[1] + 140); yield L.sleep(0.6)
    after = {k: tuple(v) for p in A.parts() for k, v in p["pos"].items()}
    L.check("a drag that starts on a button moves no handle and runs nothing", before == after)


L.run(test)
