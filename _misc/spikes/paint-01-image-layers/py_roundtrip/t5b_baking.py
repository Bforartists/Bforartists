# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Item 5: paint baked into the Render layer when Composite Over Render is active
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

for method in ('EFFECT', 'SPLICE'):
    print("=== method", method)
    reset(); s = make_scene()
    plain = render_file_array(s, "plain")
    bpy.ops.render.render(); bpy.ops.bfa_paint.paint_over_render()
    flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
    P = stack_min.layer(flat, 1)["image"]
    art = np.zeros((270, 480, 4), np.float32); art[50:100, 50:150] = (1, 0, 0, 1)
    tl.paint_layer(flat, 1, art)
    bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=False, method=method)
    bpy.ops.render.render()          # composited render now in Render Result
    R = stack_min.layer(flat, 0)["image"]
    # (a) the old route: save_render of the composited result
    comp = render_pixels.composited_pixels(s)
    print("composited save_render route: red area", comp[60:90, 60:140, :3].mean((0, 1)), "(paint IS in it)")
    # (b) refresh with the old route (reproduce)
    tl.set_pixels(R, comp)
    rep("REPRODUCED: old route puts the paint into the Render layer", np.abs(stack_min.get_pixels(R)[60:90, 60:140, :3] - (1, 0, 0)).max() < 1e-3)
    # (c) workaround tried: mute the node, save_render again without re-render
    if method == 'SPLICE':
        s.compositing_node_group.nodes["BFA Paint Over"].mute = True
        m = render_pixels.composited_pixels(s)
        print("mute node + save_render without re-render: red area", m[60:90, 60:140, :3].mean((0, 1)), "-> still baked, save_render does NOT re-run the compositor")
        s.compositing_node_group.nodes["BFA Paint Over"].mute = False
    # (d) the fix: Combined pass of the view layer from a multilayer EXR
    tl.set_pixels(R, plain)  # reset
    r = bpy.ops.bfa_paint.refresh_render_layer(image_name=flat.name)
    R = stack_min.layer(flat, 0)["image"]      # the native operators replaced the layer image
    got = stack_min.get_pixels(R)
    plain_b = render_pixels.bake_display(s, plain)      # round 8: layers hold the picture as the scene shows it
    d = np.abs(got - plain_b).max()
    rep("Refresh Render Layer (Combined pass route) does not bake the paint", d < 1e-6, "max diff to plain render %.3g" % d)
    rep("paint layer still holds the red", np.abs(stack_min.get_pixels(P) - art).max() == 0)
    bpy.ops.bfa_paint.paint_over_render()
    flat2 = [i for i in bpy.data.images if stack_min.is_stack(i) and i != flat][0]
    d2 = np.abs(stack_min.get_pixels(stack_min.layer(flat2, 0)["image"]) - plain_b).max()
    rep("second Paint Over Render with composite active: Render layer is clean", d2 < 1e-6, "max diff %.3g" % d2)
    print("flat1 name", flat.name, "flat2 name", flat2.name)
