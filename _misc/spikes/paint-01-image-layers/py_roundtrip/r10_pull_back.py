# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test: pulling a picture back into 2D after the painting was sent to 3D (windowed).
"""Pull Render / Composite / Viewport while the open painting is sent as planes, to the compositor (flat and by depth) or
to the camera. Rule under test (one set of pull operators): the picture becomes a NEW locked reference layer on top of
the open painting plus an empty Paint layer above it, always, in one undo step. Reference layers are not part of the
flat, the planes or the compositor result, so nothing the pull adds is sent back to 3D: no feedback doubling.

Round 8: the pulled layer holds the picture as the scene shows it (Standard view here: the linear render clipped to 0..1).
Pixel checks per combination: the pulled layer equals what the render shows (flat-over-render for the Combined pass with
planes, the composited picture for the compositor), the open painting's paint layer and its stored flat are untouched,
and the planes / compositor input are exactly what they were before the pull (so the next render does not change).

    bforartists.exe --factory-startup --enable-event-simulate --python r10_pull_back.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gui_common import *      # noqa: E402,F401,F403
from common import render_file_array      # noqa: E402

T = Test("r10_pull_back")
ALPHA = 0.5
BLOCK = (slice(60, 140), slice(60, 220))


class _N:
    flat_name = None

    @property
    def flat(self):
        return bpy.data.images[self.flat_name]

    @property
    def s(self):
        return bpy.context.scene


N = _N()


def stacks():
    return [i.name for i in stack_min.all_stacks()]


def clear_targets():
    sc = bpy.context.scene
    if bpy.ops.bfa_paint.show_in_camera_remove.poll():
        over(bpy.ops.bfa_paint.show_in_camera_remove, image_name=N.flat_name)
    if spike.find_planes(N.flat_name):
        over(bpy.ops.bfa_paint.camera_planes_remove, image_name=N.flat_name)
    if spike.compositor_kind(N.flat, sc) is not None:
        over(bpy.ops.bfa_paint.composite_remove)
    N.flat.bfa_paint_over.visible_in_3d = True


def refpix(name):
    img = bpy.data.images[name]
    return stack_min.get_pixels(stack_min.layer(img, stack_min.reference_layer_index(img))["image"])


def gen():
    register_addons()
    win, ie, v3 = find_areas()
    yield 0.5
    build_scene()
    sd = S["space"]
    s = N.s
    s.render.filter_size = 0.01
    plain = render_file_array(s, "r10_plain")[..., :3]
    with ctx():
        bpy.ops.render.render()
    yield 0.4
    over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED')
    N.flat_name = stack_min.all_stacks()[-1].name
    sd.image = N.flat
    a = np.zeros((270, 480, 4), np.float32)
    a[BLOCK] = (ALPHA, 0, 0, ALPHA)           # premultiplied half red
    tl.paint_layer(N.flat, 1, a)
    fl = tl.flatten_array(N.flat)
    expected_over_plain = fl[..., :3] + plain * (1 - fl[..., 3:4])
    undo_push("pull back ready")
    yield 0.3

    def render_again():
        keep = sd.image.name
        with ctx():
            bpy.ops.render.render()
        sd.image = bpy.data.images[keep]

    def pull(source):
        """Pull into the open painting; returns (new reference layer pixels, flat before == flat after, plane keys same)."""
        sd.image = N.flat
        n0 = stack_min.layer_count(N.flat)
        stack_min.refresh()                 # the lazy refresh of the stored flat must not run between the two snapshots
        flat0 = stack_min.get_pixels(N.flat).copy()
        keys0 = spike.plane_layer_keys(N.flat_name) if spike.find_planes(N.flat_name) else None
        paint0 = stack_min.get_pixels(stack_min.layer(N.flat, 1)["image"]).copy()
        if source == 'VIEWPORT':
            over(bpy.ops.bfa_paint.paint_over_viewport)
        else:
            over(bpy.ops.bfa_paint.paint_over_render, source=source)
        n1 = stack_min.layer_count(N.flat)
        T.check("%s: two layers were added to the open painting, no other image was made" % source, n1 == n0 + 2 and len(stacks()) == 1, "%d -> %d" % (n0, n1))
        stack_min.refresh()
        same_flat = float(np.abs(stack_min.get_pixels(N.flat) - flat0).max()) < 1e-6
        same_paint = float(np.abs(stack_min.get_pixels(stack_min.layer(N.flat, 1)["image"]) - paint0).max()) < 1e-6
        same_planes = keys0 is None or spike.plane_layer_keys(N.flat_name) == keys0
        T.check("%s: the paint layer and the stored flat are untouched, the planes are the same (nothing fed back)" % source,
                same_flat and same_paint and same_planes, "%s %s %s" % (same_flat, same_paint, same_planes))
        got = refpix(N.flat_name).copy()
        # drop the pulled pair again so the next case starts from the same painting: undo is one step
        undo()
        T.check("%s: one Ctrl+Z removes both layers" % source, stack_min.layer_count(N.flat) == n0)
        return got

    # planes: Render, Composite, Viewport all contain the painting, none of them is sent back
    over(bpy.ops.bfa_paint.layers_to_camera_planes, image_name=N.flat_name, near=1.5, far=5.5, method='NODES')
    yield 0.6
    render_again()
    yield 0.4
    for source in ('COMBINED', 'COMPOSITE'):
        got = pull(source)
        err = float(np.abs(got[..., :3] - np.clip(expected_over_plain, 0.0, 1.0)).max())
        T.check("planes x %s: the pulled layer equals the render (flat-over-render)" % source, err < 3e-3, "max err %.5f" % err)
        yield 0.3
    got = pull('VIEWPORT')
    v = got[BLOCK][..., 0].mean()
    T.check("planes x Viewport: the pulled snapshot shows the paint (red block)", v > 0.1, "mean red %.3f" % v)
    over(bpy.ops.bfa_paint.camera_planes_remove, image_name=N.flat_name)
    yield 0.4
    sd.image = N.flat

    # compositor flat (splice, effect): Composite contains it, Render does not
    for method in ('SPLICE', 'EFFECT'):
        over(bpy.ops.bfa_paint.composite_over_render, image_name=N.flat_name, by_depth=False, method=method)
        yield 0.5
        render_again()
        yield 0.4
        got = pull('COMBINED')
        err = float(np.abs(got[..., :3] - np.clip(plain, 0.0, 1.0)).max())
        T.check("compositor %s x Render: the pulled layer is the render without the painting" % method, err < 3e-3, "max err %.5f" % err)
        got = pull('COMPOSITE')
        err = float(np.abs(got[..., :3] - np.clip(expected_over_plain, 0.0, 1.0)).max())
        T.check("compositor %s x Composite: the pulled layer equals the composite" % method, err < 3e-3, "max err %.5f" % err)
        over(bpy.ops.bfa_paint.composite_remove)
        yield 0.3
    # depth composite
    over(bpy.ops.bfa_paint.composite_over_render, image_name=N.flat_name)
    yield 0.5
    render_again()
    yield 0.4
    got = pull('COMPOSITE')
    comp = render_file_array(N.s, "r10_depth")[..., :3]
    err = float(np.abs(got[..., :3] - np.clip(comp, 0.0, 1.0)).max())
    T.check("depth composite x Composite: the pulled layer equals the composited render", err < 3e-3, "max err %.5f" % err)
    got = pull('COMBINED')
    err = float(np.abs(got[..., :3] - np.clip(plain, 0.0, 1.0)).max())
    T.check("depth composite x Render: the Combined pass is before the compositor (no paint in it)", err < 3e-3, "max err %.5f" % err)
    over(bpy.ops.bfa_paint.composite_remove)
    yield 0.3

    # camera background x Viewport / Render
    over(bpy.ops.bfa_paint.show_in_camera, image_name=N.flat_name)
    yield 0.4
    got = pull('VIEWPORT')
    v = got[BLOCK][..., 0].mean()
    T.check("camera background x Viewport: the snapshot shows the painting's background image (red block)", v > 0.1, "mean red %.3f" % v)
    render_again()
    yield 0.3
    got = pull('COMBINED')
    err = float(np.abs(got[..., :3] - np.clip(plain, 0.0, 1.0)).max())
    T.check("camera background x Render: the render has no paint (the background is viewport only)", err < 3e-3, "max err %.5f" % err)
    over(bpy.ops.bfa_paint.show_in_camera_remove, image_name=N.flat_name)
    yield 0.3

    # master switch off: nothing is contained
    over(bpy.ops.bfa_paint.layers_to_camera_planes, image_name=N.flat_name, near=1.5, far=5.5)
    yield 0.4
    over(bpy.ops.bfa_paint.toggle_visible_3d)
    yield 0.4
    T.check("hidden with Show in 3D: the picture does not contain the painting",
            not spike.source_contains_painting(N.flat, N.s, 'COMBINED'))
    over(bpy.ops.bfa_paint.toggle_visible_3d)
    over(bpy.ops.bfa_paint.camera_planes_remove, image_name=N.flat_name)
    yield 0.3


run_gen(T, gen)
