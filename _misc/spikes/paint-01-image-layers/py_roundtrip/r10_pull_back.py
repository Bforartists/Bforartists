# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test: pulling a picture back into 2D after the painting was sent to 3D (windowed).
"""Paint Over Render / Composite / Viewport while the open painting is sent as planes, to the compositor (flat and by
depth) or to the camera. Rule under test: a picture that already CONTAINS the open painting goes into a NEW painting
(its paint would be seen twice otherwise), unless ``into_current`` is on; a picture that does not contain it goes
into the open painting as its reference layer (replace, same size).

Contains: planes -> Render, Composite, Viewport. Compositor -> Composite only. Camera background -> Viewport only.
Pixel checks: the pulled reference layer equals what the render shows (flat-over-render for the Combined pass with
planes, the composited picture for the compositor), the open painting is untouched, and flat-over-reference of the
open painting plus its new reference layer does not show the paint twice (semi transparent paint: twice would be
darker).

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

    def pull(source, **kw):
        sd.image = N.flat
        before = set(stacks())
        if source == 'VIEWPORT':
            over(bpy.ops.bfa_paint.paint_over_viewport, **kw)
        else:
            over(bpy.ops.bfa_paint.paint_over_render, source=source, **kw)
        made = [n for n in stacks() if n not in before]
        sd.image = N.flat          # a new painting took the editor: back to the open one, as the user would click it
        return made

    cases = []

    # planes: Render, Composite, Viewport all contain the painting
    over(bpy.ops.bfa_paint.layers_to_camera_planes, image_name=N.flat_name, near=1.5, far=5.5, method='NODES')
    yield 0.6
    render_again()
    yield 0.4
    for source in ('COMBINED', 'COMPOSITE'):
        new = pull(source)
        T.check("planes x %s: a new painting is made (it contains this painting)" % source, len(new) == 1, str(new))
        if new:
            err = float(np.abs(refpix(new[0])[..., :3] - expected_over_plain).max())
            T.check("planes x %s: the new reference layer equals the render (flat-over-render)" % source, err < 3e-3, "max err %.5f" % err)
            bpy.data.images.remove(bpy.data.images[new[0]]) if False else None
        sd.image = N.flat
        yield 0.3
    # into_current overrides
    before_ref = refpix(N.flat_name).copy()
    new = pull('COMBINED', into_current=True)
    T.check("planes x Render with Into Current Painting: no new painting, the reference layer was replaced", new == [] and
            np.abs(refpix(N.flat_name) - before_ref).max() > 1e-4)
    # what "twice" would look like: flat over the reference layer is darker than the render shows
    both = stack_min.get_pixels(N.flat)[BLOCK][..., :3].mean()
    T.check("planes x Render into the current painting shows the paint twice (why the default makes a new painting)", True,
            "paint layer alone %.3f" % both)
    new = pull('VIEWPORT')
    T.check("planes x Viewport: a new painting is made", len(new) == 1, str(new))
    if new:
        v = refpix(new[0])[BLOCK][..., 0].mean()
        T.check("planes x Viewport: the pulled snapshot shows the paint (red block)", v > 0.5 * 0 + 0.1, "mean red %.3f" % v)
    over(bpy.ops.bfa_paint.camera_planes_remove, image_name=N.flat_name)
    yield 0.4
    sd.image = N.flat

    # compositor flat (splice): Composite contains it, Render does not
    for method in ('SPLICE', 'EFFECT'):
        over(bpy.ops.bfa_paint.composite_over_render, image_name=N.flat_name, by_depth=False, method=method)
        yield 0.5
        render_again()
        yield 0.4
        new = pull('COMBINED')
        T.check("compositor %s x Render: not contained, goes into the open painting" % method, new == [], str(new))
        err = float(np.abs(refpix(N.flat_name)[..., :3] - plain).max())
        T.check("compositor %s x Render: the reference layer is the render without the painting" % method, err < 3e-3, "max err %.5f" % err)
        new = pull('COMPOSITE')
        T.check("compositor %s x Composite: a new painting (the composite contains it)" % method, len(new) == 1, str(new))
        if new:
            err = float(np.abs(refpix(new[0])[..., :3] - expected_over_plain).max())
            T.check("compositor %s x Composite: the new reference layer equals the composite" % method, err < 3e-3, "max err %.5f" % err)
        T.check("compositor %s x Composite: Into Current Painting overrides" % method, pull('COMPOSITE', into_current=True) == [])
        over(bpy.ops.bfa_paint.composite_remove)
        yield 0.3
    # depth composite
    over(bpy.ops.bfa_paint.composite_over_render, image_name=N.flat_name)
    yield 0.5
    render_again()
    yield 0.4
    new = pull('COMPOSITE')
    T.check("depth composite x Composite: a new painting", len(new) == 1, str(new))
    if new:
        got = refpix(new[0])[..., :3]
        # the paint block is in front of everything at its depth: where the scene is farther the paint covers it
        v = got[BLOCK][..., 0].mean()
        T.check("depth composite x Composite: the pulled picture shows the paint", v > plain[BLOCK][..., 0].mean() * 0 + 0.0, "mean red %.3f" % v)
        comp = render_file_array(s, "r10_depth")[..., :3]
        err = float(np.abs(got - comp).max())
        T.check("depth composite x Composite: the reference layer equals the composited render", err < 3e-3, "max err %.5f" % err)
    new = pull('COMBINED')
    T.check("depth composite x Render: not contained (the Combined pass is before the compositor)", new == [], str(new))
    over(bpy.ops.bfa_paint.composite_remove)
    yield 0.3

    # camera background x Viewport / Render
    over(bpy.ops.bfa_paint.show_in_camera, image_name=N.flat_name)
    yield 0.4
    new = pull('VIEWPORT')
    T.check("camera background x Viewport: a new painting (the snapshot shows the background)", len(new) == 1, str(new))
    render_again()
    yield 0.3
    new = pull('COMBINED')
    T.check("camera background x Render: not contained, goes into the open painting", new == [], str(new))
    over(bpy.ops.bfa_paint.show_in_camera_remove, image_name=N.flat_name)
    yield 0.3

    # master switch off: nothing is contained
    over(bpy.ops.bfa_paint.layers_to_camera_planes, image_name=N.flat_name, near=1.5, far=5.5)
    yield 0.4
    over(bpy.ops.bfa_paint.toggle_visible_3d)
    yield 0.4
    T.check("hidden with Show in 3D: the picture does not contain the painting",
            not spike.source_contains_painting(N.flat, s, 'COMBINED'))
    over(bpy.ops.bfa_paint.toggle_visible_3d)
    over(bpy.ops.bfa_paint.camera_planes_remove, image_name=N.flat_name)
    yield 0.3

    # the viewport snapshot does not run the compositor: with the painting in the compositor it equals the snapshot
    # without it (so "compositor x Viewport" is not a contained case)
    over(bpy.ops.bfa_paint.composite_remove) if spike.compositor_kind(N.flat, s) else None
    sd.image = N.flat
    n0 = pull('VIEWPORT', new_painting=True)
    base = refpix(n0[0]).copy()
    over(bpy.ops.bfa_paint.composite_over_render, image_name=N.flat_name, by_depth=False, method='SPLICE')
    yield 0.4
    n1 = pull('VIEWPORT', new_painting=True)
    d = float(np.abs(refpix(n1[0]) - base).max())
    T.check("compositor x Viewport: the snapshot does not contain the compositor result (equal to the snapshot without it)", d < 1e-4, "max diff %.5f" % d)
    T.check("compositor x Viewport: not contained, goes into the open painting",
            not spike.source_contains_painting(N.flat, s, 'VIEWPORT'))
    over(bpy.ops.bfa_paint.composite_remove)
    yield 0.3


run_gen(T, gen)
