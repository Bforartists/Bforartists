# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# The whole loops as scripted walks. Every user action is one numbered "click"; paint strokes count as "paint".
# Run: bforartists -b --factory-startup --python r3_loops.py
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *      # noqa: E402,F401,F403

TOL = 1e-4
clicks = []


def click(label):
    clicks.append(label)


def paint(flat, rect=(slice(60, 120), slice(80, 200)), color=(1.0, 0.8, 0.0, 1.0)):
    """Stand-in for brush strokes on the active layer: write the pixels, then flatten like the editor does."""
    ai = stack_min.layer(flat, flat["bfa_paint"]["active"])
    a = stack_min.get_pixels(ai["image"]).copy()
    a[rect] = color
    tl.set_pixels(ai["image"], a)
    tl.flatten(flat)
    click("paint")


def over(flat, bg):
    f = stack_min.get_pixels(flat)
    return f[..., :3] + bg[..., :3] * (1 - f[..., 3:4])


def loop_3d_2d_3d():
    reset()
    s = make_scene()
    s.render.filter_size = 0.01
    clicks.clear()
    # 3D -> 2D
    render = render_array(s)
    click("Render (F12)")
    file_render = render_file_array(s, "r3_render")        # the same render through a file, for the comparison
    bpy.ops.bfa_paint.paint_over_render()
    click("Paint Over Render")
    flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
    ref = stack_min.layer(flat, 0)
    pnt = stack_min.layer(flat, 1)
    # round 8: the pulled layer holds the picture as the scene shows it (display-referred), see render_pixels.bake_display
    d = np.abs(stack_min.get_pixels(ref["image"])[..., :3] - render_pixels.bake_display(s, file_render)[..., :3]).max()
    check("3D->2D reference layer equals the render pixels (baked through the scene's view)", d < TOL, "max diff %.2e" % d)
    check("3D->2D size is the render size", tuple(flat.size) == (s.render.resolution_x, s.render.resolution_y) == tuple(ref["image"].size), str(tuple(flat.size)))
    check("3D->2D colour space: float, linear, premultiplied", flat.is_float and ref["image"].is_float
          and flat.colorspace_settings.name == ref["image"].colorspace_settings.name and flat.alpha_mode == 'PREMUL' and ref["image"].alpha_mode == 'PREMUL',
          "%s / %s / %s" % (flat.colorspace_settings.name, ref["image"].colorspace_settings.name, flat.alpha_mode))
    check("3D->2D paint layer is empty and active, reference locked", np.abs(stack_min.get_pixels(pnt["image"])).max() == 0
          and flat["bfa_paint"]["active"] == 1 and ref["locked"] == 1 and ref["reference"] == 1 and pnt["locked"] == 0)
    # 2D edit
    paint(flat)
    exp_flat = np.zeros((flat.size[1], flat.size[0], 4), np.float32)
    exp_flat[60:120, 80:200] = (1.0, 0.8, 0.0, 1.0)
    check("2D edit: flat is the paint only, render + paint equals expected", np.abs(stack_min.get_pixels(flat) - exp_flat).max() < 1e-6)
    # 2D -> 3D, three ways
    bpy.ops.bfa_paint.show_in_camera(image_name=flat.name)
    click("Send to Camera")
    bg = s.camera.data.background_images[0]
    check("2D->3D camera: background image is the painting, in front", bg.image == flat and bg.display_depth == 'FRONT')
    bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=False)
    click("Send to Compositor")
    comp = render_file_array(s, "r3_comp")
    d = np.abs(comp[..., :3] - over(flat, file_render)).max()
    check("2D->3D compositor: final render equals render + paint", d < 2e-3, "max diff %.2e" % d)
    bpy.ops.bfa_paint.composite_remove()
    click("Remove from Compositor")
    s.render.filter_size = 0.01
    bpy.data.objects["Plane"].location.z = -40
    file_render = render_file_array(s, "r3_render2")
    bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1.5, far=5.5, bias=0.0, method='NODES')
    click("Layers to Planes")
    pl = render_file_array(s, "r3_planes")
    for o in spike.find_planes(flat.name):
        o.hide_render = True
    bg_only = render_file_array(s, "r3_bg")
    d = np.abs(pl[..., :3] - over(flat, bg_only)).max()
    check("2D->3D planes: render equals render + paint", d < 2.5e-3, "max diff %.2e" % d)
    for o in spike.find_planes(flat.name):
        o.hide_render = False
    # again 3D: change the scene, render, refresh
    paint_before = stack_min.get_pixels(pnt["image"]).copy()
    ref_before = stack_min.get_pixels(ref["image"]).copy()
    bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=False)
    s.objects["BrightCube"].location.x = 0.5
    s.objects["Ball"].scale = (0.6, 0.6, 0.6)
    new_render = render_array(s)
    click("Render (F12)")
    bpy.ops.bfa_paint.refresh_render_layer(image_name=flat.name)
    click("Refresh Render")
    ref, pnt = stack_min.layer(flat, 0), stack_min.layer(flat, 1)     # the native operators replaced the layer: old views are stale
    ref_after = stack_min.get_pixels(ref["image"])
    check("again 3D: Refresh Render swapped the reference, paint untouched",
          np.abs(ref_after - ref_before).max() > 0.05 and np.array_equal(stack_min.get_pixels(pnt["image"]), paint_before),
          "reference changed by %.2f" % np.abs(ref_after - ref_before).max())
    check("again 3D: flat unchanged by the refresh", np.abs(stack_min.get_pixels(flat) - exp_flat).max() < 1e-6)
    # all three outputs follow with no further click
    for o in spike.find_planes(flat.name):
        o.hide_render = True
    bg2 = render_file_array(s, "r3_bg2")
    for o in spike.find_planes(flat.name):
        o.hide_render = False
    # compositor and planes would both draw the paint: judge each one alone
    bpy.ops.bfa_paint.camera_planes_remove(image_name=flat.name)
    comp2 = render_file_array(s, "r3_comp2")
    d = np.abs(comp2[..., :3] - over(flat, bg2)).max()
    check("again 3D: compositor output follows the new render (no click)", d < 2.5e-3, "max diff %.2e" % d)
    bpy.ops.bfa_paint.composite_remove()
    bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1.5, far=5.5, bias=0.0, method='NODES')
    pl2 = render_file_array(s, "r3_planes2")
    d = np.abs(pl2[..., :3] - over(flat, bg2)).max()
    check("again 3D: planes render follows the new render (no click)", d < 2.5e-3, "max diff %.2e" % d)
    check("again 3D: camera background still the same painting", s.camera.data.background_images[0].image == flat)
    print("INFO loop 3D -> 2D -> 3D -> again: user actions %s" % clicks, flush=True)


def loop_3d_2d_compositor():
    reset()
    s = make_scene()
    s.render.filter_size = 0.01
    clicks.clear()
    render_array(s)
    click("Render (F12)")
    plain = render_file_array(s, "r3b_plain")
    bpy.ops.bfa_paint.paint_over_render()
    click("Paint Over Render")
    flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
    paint(flat)
    bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=False)
    click("Send to Compositor")
    final = render_file_array(s, "r3b_final")
    click("Render (F12)")
    d = np.abs(final[..., :3] - over(flat, plain)).max()
    check("3D->2D->compositor: the next render has the paint in it", d < 2e-3, "max diff %.2e" % d)
    # painting more updates the next render without any click
    paint(flat, rect=(slice(150, 200), slice(300, 400)), color=(0, 0, 1, 1))
    final2 = render_file_array(s, "r3b_final2")
    d = np.abs(final2[..., :3] - over(flat, plain)).max()
    check("3D->2D->compositor: more paint reaches the next render with no click", d < 2e-3 and np.abs(final2 - final).max() > 0.3, "max diff %.2e" % d)
    print("INFO loop 3D -> 2D -> compositor: user actions %s" % clicks, flush=True)


def loop_compositor_2d_compositor():
    reset()
    s = make_scene()
    s.render.filter_size = 0.01
    clicks.clear()
    ng = spike._ensure_comp_tree(s)       # the user's own compositor: render layers -> invert -> output
    rl = next(n for n in ng.nodes if n.bl_idname == 'CompositorNodeRLayers')
    out = spike._group_output(ng)
    inv = ng.nodes.new("CompositorNodeInvert")
    ng.links.new(rl.outputs["Image"], inv.inputs[0])
    ng.links.new(inv.outputs[0], out.inputs[0])
    s.render.use_compositing = True
    composite = render_array(s)
    click("Render (F12)")
    composite_file = render_file_array(s, "r3c_composite")
    bpy.ops.bfa_paint.paint_over_render(source='COMPOSITE')
    click("Paint Over Render (Composite)")
    flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
    ref = stack_min.get_pixels(stack_min.layer(flat, 0)["image"])
    d = np.abs(ref[..., :3] - render_pixels.bake_display(s, composite_file)[..., :3]).max()
    check("compositor->2D: the reference layer is the composited (inverted) picture", d < TOL, "max diff %.2e" % d)
    paint(flat)
    bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=False)
    click("Send to Compositor")
    final = render_file_array(s, "r3c_final")
    click("Render (F12)")
    d = np.abs(final[..., :3] - over(flat, composite_file)).max()
    check("compositor->2D->compositor: final = user's composite + paint", d < 2e-3, "max diff %.2e" % d)
    # The painting, not the render, is what the compositor effect uses: the user's nodes are untouched
    names = sorted(n.name for n in s.compositing_node_group.nodes)
    check("compositor->2D->compositor: the user's node tree was not modified", all(not n.startswith("BFA") for n in names), str(names))
    print("INFO loop compositor -> 2D -> compositor: user actions %s" % clicks, flush=True)


if __name__ == "__main__":
    loop_3d_2d_3d()
    loop_3d_2d_compositor()
    loop_compositor_2d_compositor()
    finish("r3")
