# SPDX-License-Identifier: GPL-2.0-or-later
"""Shared set-up of the second check's own live tests."""
import live_boot
import live_lib as L
import live_e as E
import bpy, os, json, time
import numpy as np
from mathutils import Vector
from bfa_rigging import drop, adjust as A, editor, overlay, tool, hint, mirror, wizard as W
from live_t_common import *


def over(typ='WINDOW'):
    w, a = L.area3d()
    return bpy.context.temp_override(window=w, screen=w.screen, area=a, region=L.region(a, typ))


def body_obj():
    return max((o for o in bpy.context.scene.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices))


def pts(body):
    V = np.array([tuple(body.matrix_world @ v.co) for v in body.data.vertices])
    lo, hi = V.min(0), V.max(0)
    H = hi[2] - lo[2]; cx = (lo[0] + hi[0]) / 2
    def at(x):
        s = V[np.abs(V[:, 0] - x) < 0.015 * H]
        return Vector((x, float((s[:, 1].min() + s[:, 1].max()) / 2), float((s[:, 2].min() + s[:, 2].max()) / 2)))
    return dict(arm=at(cx + 0.27 * H), arm_r=at(cx - 0.27 * H), leg=Vector((cx + 0.06 * H, 0, lo[2] + 0.30 * H)), H=H, cx=cx)


def start(height=480, centre=(520, 400), mirror_x=False):
    yield L.sleep(1.0)
    yield from E.escape_splash()
    b = body_obj()
    b.location.x -= pts(b)["cx"]
    bpy.context.view_layer.update()
    yield from L.frame_on([b], height_px=height, centre_px=centre)
    with over():
        bpy.ops.bfa_rig.armature_assets_add()
        bpy.ops.ed.undo_push(message="Add")
    bpy.context.edit_object.data.use_mirror_x = mirror_x
    yield L.sleep(1.0)


def views():
    return [(s.name, i, a.spaces.active.overlay.show_bones) for s in bpy.data.screens for i, a in enumerate(s.areas) if a.type == 'VIEW_3D']


def mode(m):
    with over():
        bpy.ops.object.mode_set(mode=m)
