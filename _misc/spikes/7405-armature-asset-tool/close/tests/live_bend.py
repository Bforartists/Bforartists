# SPDX-License-Identifier: GPL-2.0-or-later
"""BFA #7405: the bend arrow of a knee seen face on and from the side, by pixels (its colour is there, more than a flat line would give), with the preferences' anti-aliasing on and off
(point 6). run_live.ps1 -Script live_bend.py -Tag bend -Blend blend/body3d.blend"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_boot
import live_lib as L
import live_e as E
import bpy
import numpy as np
from mathutils import Vector
from bfa_rigging import adjust as A, tool, overlay, prefs_aa
import live_t_common as T
from live_pix import grab, limb_point


def arrow_pixels(img, reg, rv3d, p):
    """(pixels in the arrow's colour around its tip, pixels in a blend of it: the soft rim)"""
    e, tip = A.bend_arrow(p)[0][:2]
    pts = [overlay.project(reg, rv3d, v) for v in (e, tip)]
    x0 = int(reg.x + min(q[0] for q in pts) - 24); x1 = int(reg.x + max(q[0] for q in pts) + 24)
    y0 = int(reg.y + min(q[1] for q in pts) - 24); y1 = int(reg.y + max(q[1] for q in pts) + 24)
    c = img[y0:y1, x0:x1]
    pink = (c[..., 0] > 0.25) & (c[..., 2] > 0.2) & (c[..., 1] < 0.6 * c[..., 0]) & (c[..., 2] > 0.6 * c[..., 0])
    return int(pink.sum())


def test():
    yield L.sleep(1.0)
    yield from E.escape_splash()
    ms = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    body = max(ms, key=lambda o: len(o.data.vertices)); body.location.x = 0.0
    bpy.context.scene.cursor.location = (0, 0, 0)
    yield from E.add_armature_assets()
    yield L.sleep(1.5)
    yield from L.frame_on(ms, height_px=470, centre_px=(520, 420))
    bpy.context.edit_object.data.use_mirror_x = False
    H = body.dimensions.z
    yield from T.drop_tile("leg", T.rpos(limb_point(body, 0.06 * H, 0.30 * H)))
    p = A.current()
    knee = bpy.context.edit_object.matrix_world @ p["pos"][p["joint_names"][1]]
    for axis, name in (('FRONT', "face_on"), ('RIGHT', "side")):
        yield from L.frame_on(ms, height_px=1500, centre_px=(520, 450), axis=axis, focus=knee)
        L.send('MOUSEMOVE', 'NOTHING', 200, 600)
        yield L.sleep(1.0)
        reg, rv3d = L.region(L.area3d()[1], 'WINDOW'), L.area3d()[1].spaces.active.region_3d
        n = arrow_pixels(grab(), reg, rv3d, p)
        L.check("%s: the bend arrow is a solid, not a hair line" % name, n > 120, pixels=n)
        L.screenshot("bend_%s" % name)
    # ---- three quarters: between face on and the side
    from mathutils import Quaternion
    import math
    rv3d = L.area3d()[1].spaces.active.region_3d
    rv3d.view_rotation = Quaternion((0, 0, 1), math.radians(40)) @ Quaternion((1, 0, 0), math.radians(75))
    rv3d.view_location = knee
    L.region(L.area3d()[1], 'WINDOW').tag_redraw()
    yield L.sleep(1.0)
    n = arrow_pixels(grab(), L.region(L.area3d()[1], 'WINDOW'), rv3d, p)
    L.check("three quarters: the bend arrow is a solid", n > 120, pixels=n)
    L.screenshot("bend_three_quarter")
    with L.override():
        bpy.ops.view3d.view_axis(type='RIGHT')
    yield L.sleep(0.8)
    # ---- point 6: with nothing but the tool's drawings in the view, the preference changes their edges
    space = L.area3d()[1].spaces.active
    body.hide_viewport = True
    space.overlay.show_floor = space.overlay.show_ortho_grid = space.overlay.show_axis_x = space.overlay.show_axis_y = space.overlay.show_axis_z = False
    system = bpy.context.preferences.system
    shots = {}
    for key, aa, wires in (("on", '8', True), ("off", 'OFF', True), ("nowires", '8', False)):
        system.viewport_aa, system.use_overlay_smooth_wire = aa, wires
        A._redraw()
        yield L.sleep(1.5)
        reg = L.region(L.area3d()[1], 'WINDOW')
        pts = [q for _u, _n, q in overlay.handle_points(reg, space.region_3d)] + [overlay.project(reg, space.region_3d, v) for v in A.bend_arrow(p)[0]]
        q = overlay.project(reg, space.region_3d, A.bend_arrow(p)[0][1])
        shots[key] = grab()[int(reg.y + q[1] - 20):int(reg.y + q[1] + 20), int(reg.x + q[0] - 20):int(reg.x + q[0] + 20)].copy()
        L.check("%s: smooth() follows the preferences" % key, prefs_aa.smooth() == (key == "on"))
    changed = int((np.abs(shots["on"] - shots["off"]).max(axis=2) > 0.04).sum())
    L.check("anti-aliasing off draws the edges differently", changed > 10, pixels=changed)
    L.check("Viewport AA off and Smooth Wires off look the same", float(np.abs(shots["off"] - shots["nowires"]).max()) < 0.05, worst=float(np.abs(shots["off"] - shots["nowires"]).max()))


L.run(test)
