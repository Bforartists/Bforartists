# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test: Pull Viewport leaves the 3D View exactly as it was (windowed, real 3D View).
"""``render_pixels.viewport_pixels`` looks through the camera for its snapshot and puts the user's 3D View back: location,
rotation, distance, perspective, axis (Top / Front ... orthographic) view, camera zoom / offset and the lock flags have to be
identical before and after, in a free perspective view, in Top orthographic, in camera view and in local view, and also when
the render fails (the restore is in a ``finally``).

    bforartists.exe --factory-startup --enable-event-simulate --python u4_view_restore.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui_common import *      # noqa: E402,F401,F403
from ui_common import spike  # noqa: E402
from bfa_paint_roundtrip_spike import render_pixels as rp      # noqa: E402

T = Test("u4_view_restore")


def view_state(v3):
    sp = v3.spaces.active
    r = sp.region_3d
    return (r.view_perspective, tuple(r.view_location), tuple(r.view_rotation), r.view_distance, r.is_orthographic_side_view,
            r.view_camera_zoom, tuple(r.view_camera_offset), sp.lock_camera, sp.lock_object is None, sp.lock_cursor, sp.local_view is not None)


def gen():
    win, ie, v3 = yield from setup_ui_window()
    build_scene()
    sp3 = v3.spaces.active
    r3 = sp3.region_3d
    v3region = next(r for r in v3.regions if r.type == 'WINDOW')

    def over3d():
        return bpy.context.temp_override(window=S["win"], area=v3, region=v3region, space_data=sp3)

    def check(label, setup):
        setup()
        before = view_state(v3)
        rp.viewport_pixels(bpy.context)
        after = view_state(v3)
        T.check("%s: the 3D View is bit-identical after Pull Viewport" % label, before == after, "" if before == after else "%s -> %s" % (before, after))
        return before == after

    r3.view_perspective = 'PERSP'
    from mathutils import Quaternion
    r3.view_rotation = Quaternion((0.8, 0.4, 0.2, 0.3)).normalized()
    r3.view_distance = 12.5
    check("user perspective, rotated", lambda: None)
    yield 0.3

    def top():
        with over3d():
            bpy.ops.view3d.view_axis(type='TOP')
    check("Top orthographic (axis view)", top)
    T.check("  (it was an axis view before)", r3.is_orthographic_side_view)
    yield 0.3

    def cam():
        r3.view_perspective = 'CAMERA'
    check("camera view", cam)
    yield 0.3

    def local():
        r3.view_perspective = 'PERSP'
        ob = bpy.context.scene.objects.get("Cube") or next(o for o in bpy.context.scene.objects if o.type == 'MESH')
        for o in bpy.context.scene.objects:
            o.select_set(o == ob)
        bpy.context.view_layer.objects.active = ob
        with over3d():
            bpy.ops.view3d.localview()
    check("local view", local)
    with over3d():
        bpy.ops.view3d.localview()
    yield 0.3

    # error path: the render fails, the view still comes back
    r3.view_perspective = 'PERSP'
    with over3d():
        bpy.ops.view3d.view_axis(type='FRONT')
    before = view_state(v3)
    real = bpy.ops.render.opengl

    class Boom:
        def __call__(self, *a, **k):
            raise RuntimeError("simulated render failure")
    orig = rp.bpy.ops.render
    try:
        import types
        fake = types.SimpleNamespace(opengl=Boom())
        rp.bpy = types.SimpleNamespace(ops=types.SimpleNamespace(render=fake, view3d=bpy.ops.view3d), data=bpy.data, context=bpy.context, types=bpy.types)
        try:
            rp.viewport_pixels(bpy.context)
        except Exception as e:
            T.log("render failed as set up:", e)
    finally:
        rp.bpy = bpy
    after = view_state(v3)
    T.check("on a render error the 3D View is restored too (Front axis view)", before == after, "" if before == after else "%s -> %s" % (before, after))


run_gen(T, gen)
