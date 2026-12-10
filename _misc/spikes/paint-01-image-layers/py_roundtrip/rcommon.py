# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test helpers for the r*.py tests
import time

from common import *       # noqa: F401,F403
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

FAILS = []
ROBUST = False      # Cycles: noise, compare the 99.9th percentile instead of the maximum


def check(label, ok, extra=""):
    if not ok:
        FAILS.append(label)
    return rep(label, bool(ok), extra)


def finish(name):
    print("%s: %d failed %s" % (name, len(FAILS), FAILS), flush=True)


COLS = [(1, 0, 0, 1), (0, 0.8, 0, 1), (0, 0.2, 1, 1), (1, 1, 0, 1), (1, 0, 1, 1), (0, 1, 1, 1),
        (1, .5, 0, 1), (.5, 0, 1, 1)]


def make_stack(s, npaint=3, border=True, render=True):
    """Render layer (reference) + npaint paint layers, each with a coloured border."""
    if render:
        bpy.ops.render.render()
    bpy.ops.bfa_paint.paint_over_render()
    flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
    w, h = flat.size
    for k in range(npaint):
        a = np.zeros((h, w, 4), np.float32)
        c = COLS[k % len(COLS)]
        if border:
            m = 4 + 6 * k
            a[m:m + 4, m:w - m] = c
            a[h - m - 4:h - m, m:w - m] = c
            a[m:h - m, m:m + 4] = c
            a[m:h - m, w - m - 4:w - m] = c
            if k == 1:
                a[h // 2 - 20:h // 2 + 20, w // 2 - 30:w // 2 + 30] = (0, 0.4, 0, 0.5)
        else:
            a[h // 5:h // 2, w // 10:w // 3] = c
        if k == 0:
            tl.set_pixels(stack_min.layer(flat, 1)["image"], a)
        else:
            tl.add_layer(flat, "P%d" % k, a)
    tl.flatten(flat)
    return flat


def plane_quads(flat, s):
    """World-space corner lists of every plane quad, for drivers (objects) and nodes (evaluated mesh)."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    quads = []
    for ob in spike.find_planes(flat.name):
        if ob.get(spike.planes_drivers.PLANE_METHOD) == 'NODES':
            ev = ob.evaluated_get(dg)
            me = ev.to_mesh()
            for p in me.polygons:
                quads.append([ev.matrix_world @ me.vertices[v].co for v in p.vertices])
            ev.to_mesh_clear()
        else:
            quads.append([ob.matrix_world @ Vector(v) for v in ((-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0))])
    return quads


def corner_dev(flat, s):
    """Worst deviation of the plane corners from the camera frame corners (0..1 in camera view)."""
    worst = 0.0
    quads = plane_quads(flat, s)
    for q in quads:
        pts = [world_to_camera_view(s, s.camera, c) for c in q]
        exp = [(0, 0), (1, 0), (1, 1), (0, 1)]
        # order independent: match each expected corner with the closest point
        for e in exp:
            worst = max(worst, min(abs(p.x - e[0]) + abs(p.y - e[1]) for p in pts))
    return worst, len(quads)


def plane_depths(flat, s):
    return sorted(round(world_to_camera_view(s, s.camera, q[0]).z, 4) for q in plane_quads(flat, s))


def render_both(s, flat, label, tol=2.5e-3, hide=None):
    """Render with and without the planes. Returns (max abs error vs flat over scene, array)."""
    s.render.filter_size = 0.01
    pl = spike.find_planes(flat.name)
    for o in pl:
        o.hide_render = True
    bg = render_file_array(s, "bg")
    for o in pl:
        o.hide_render = False
    out = render_file_array(s, "pl")
    fl = tl.flatten_array(flat)
    exp = fl[..., :3] + bg[..., :3] * (1 - fl[..., 3:4])
    d = np.abs(out[..., :3] - exp)
    if ROBUST:      # Cycles noise: the scene behind the paint differs by sampling, so judge opaque paint pixels only
        m = fl[..., 3] > 0.99
        e = m.copy()          # erode by one pixel: Cycles' edge pixels differ by about a tenth of a pixel
        e[1:-1, 1:-1] = m[1:-1, 1:-1] & m[:-2, 1:-1] & m[2:, 1:-1] & m[1:-1, :-2] & m[1:-1, 2:]
        m = e
        return float(d[m].max()) if m.any() else 0.0, float(d[m].mean()) if m.any() else 0.0, out, exp
    return float(d.max()), float(d.mean()), out, exp
