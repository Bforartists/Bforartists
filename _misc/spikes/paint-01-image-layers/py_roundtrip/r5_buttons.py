# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Every button: poll states, run twice (no duplicates), remove, save + reload. Undo/redo needs a window: r4_gui.py.
# Run: bforartists -b --factory-startup --python r5_buttons.py
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rcommon import *      # noqa: E402,F401,F403

OPS = ("paint_over_render", "paint_over_viewport", "refresh_render_layer", "show_in_camera", "show_in_camera_remove",
       "composite_over_render", "composite_remove", "layers_to_camera_planes", "camera_planes_remove", "toggle_target")


def polls():
    return {n: bool(getattr(bpy.ops.bfa_paint, n).poll()) for n in OPS}


def want(**kw):
    return kw


def expect(label, got, **exp):
    bad = {k: (got[k], v) for k, v in exp.items() if got[k] != v}
    check(label, not bad, "unexpected (got, want): %s" % bad if bad else "")


if __name__ == "__main__":
    reset()
    s = make_scene()
    s.render.filter_size = 0.01
    # --- nothing rendered, no painting
    expect("polls: empty scene", polls(), paint_over_render=False, paint_over_viewport=True, refresh_render_layer=False,
           show_in_camera=False, show_in_camera_remove=False, composite_over_render=False, composite_remove=False,
           layers_to_camera_planes=False, camera_planes_remove=False, toggle_target=False)
    c = s.camera
    s.camera = None
    expect("polls: no camera disables Paint Over Viewport", polls(), paint_over_viewport=False)
    s.camera = c
    bpy.ops.render.render()
    expect("polls: after a render", polls(), paint_over_render=True, refresh_render_layer=False, show_in_camera=False)
    # --- a painting
    bpy.ops.bfa_paint.paint_over_render()
    flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
    expect("polls: with a painting, nothing sent yet", polls(), refresh_render_layer=True, show_in_camera=True,
           show_in_camera_remove=False, composite_over_render=True, composite_remove=False, layers_to_camera_planes=True,
           camera_planes_remove=False, toggle_target=True)
    paintimg = stack_min.layer(flat, 1)["image"]
    a = np.zeros((270, 480, 4), np.float32)
    a[40:100, 60:180] = (0.0, 0.6, 0.0, 0.6)
    tl.set_pixels(paintimg, a)
    tl.flatten(flat)
    # --- each button twice
    for _ in range(2):
        bpy.ops.bfa_paint.show_in_camera(image_name=flat.name, opacity=0.7)
    check("Send to Camera twice: one background image, opacity kept", len(s.camera.data.background_images) == 1
          and abs(s.camera.data.background_images[0].alpha - 0.7) < 1e-6)
    for _ in range(2):
        bpy.ops.bfa_paint.composite_over_render(image_name=flat.name, by_depth=False)
    ours = lambda: [e.name for e in s.compositor_effects if e.name == spike.FX_NAME]       # the scene has its own effect too
    check("Send to Compositor twice: one effect of ours", len(ours()) == 1, str([e.name for e in s.compositor_effects]))
    for method in ('DRIVERS', 'NODES', 'DRIVERS'):
        for _ in range(2):
            bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1.5, far=5.5, bias=0, method=method)
        pl = spike.find_planes(flat.name)
        check("Layers to Planes twice (%s): one set (1 paint layer), no leftovers of the other method" % method,
              len(pl) == 1 and all(o.get("bfa_paint_method") == method for o in pl),
              "%d objects, %d controllers" % (len(pl), len([o for o in bpy.data.objects if o.get("bfa_paint_controller")])))
    for m in ('NODES', 'DRIVERS'):
        bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1.5, far=5.5, bias=0, method=m)
    expect("polls: everything sent", polls(), show_in_camera_remove=True, composite_remove=True, camera_planes_remove=True)
    # --- Paint Over Render twice makes a second painting by design
    n0 = len(stack_min.all_stacks())
    bpy.ops.bfa_paint.paint_over_render()
    check("Paint Over Render twice makes two paintings (each click = a new painting)", len(stack_min.all_stacks()) == n0 + 1)
    for st in stack_min.all_stacks():
        if st != flat:
            bpy.data.images.remove(st)
    # --- save + reload
    exp = stack_min.get_pixels(flat).copy()
    path = os.path.join(TMP, "r5.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, check_existing=False)
    bpy.ops.wm.open_mainfile(filepath=path)
    s = bpy.context.scene
    flat = [i for i in bpy.data.images if stack_min.is_stack(i)][0]
    check("reload: flat pixels identical", np.abs(stack_min.get_pixels(flat) - exp).max() < 1e-6)
    check("reload: layer images are packed and keep their pixels", all(stack_min.layer(flat, i)["image"].packed_file is not None
                                                                         for i in range(stack_min.layer_count(flat))))
    expect("reload: polls (render result is gone)", polls(), paint_over_render=False, show_in_camera_remove=True,
           composite_remove=True, camera_planes_remove=True)
    check("reload: camera background and effect are still there", len(s.camera.data.background_images) == 1 and len([e for e in s.compositor_effects if e.name == spike.FX_NAME]) == 1)
    s.camera.data.lens = 24
    dev, n = corner_dev(flat, s)
    check("reload: planes still follow the camera", dev < 1e-4 and n == 1, "dev %.2e, %d quads" % (dev, n))
    # settings survive and the handler still works after a reload
    spike.sync.set_settings(flat, 2.0, 6.0, 0.0)
    flat.update_tag()
    bpy.context.view_layer.update()
    got = plane_depths(flat, s)
    check("reload: changing Near reaches the planes (handler is active after a load)", got == [2.0], str(got))
    for nm in ("show_in_camera_remove", "composite_remove", "camera_planes_remove"):
        getattr(bpy.ops.bfa_paint, nm)(**({} if nm == "composite_remove" else {"image_name": flat.name}))
    expect("reload: everything removed, polls back", polls(), show_in_camera_remove=False, composite_remove=False,
           camera_planes_remove=False)
    check("remove left nothing behind (objects, effects, node groups, backgrounds)",
          not [o for o in bpy.data.objects if o.get("bfa_paint_plane")] and not [e for e in s.compositor_effects if e.name == spike.FX_NAME]
          and not s.camera.data.background_images and not [g for g in bpy.data.node_groups if g.name.startswith("BFA Paint")],
          str([g.name for g in bpy.data.node_groups]))
    finish("r5")
