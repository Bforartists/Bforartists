# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# BFA - research spike test: the Paint Over rework after the first hands-on test (windowed).
"""Windowed checks of the reworked Paint Over operators, with real undo / redo and the contexts the buttons give:

  A  operator panels: every internal property is hidden, every artist-facing property has a name and a tooltip,
     every operator has a description
  B  Pull Render / Composite / Viewport with a layered painting open: a locked reference layer plus an empty Paint
     layer on top (same size or resampled), one undo step; an image without layers = a new layered image
  C  item 13: an image without layers in the editor: Back to 3D polls false with the "Convert" message, the Pull operators
     still make a layered image, Convert to Layered Image works
  D  item 8: Send to Camera / Remove from every entry point (Image Editor, tool shelf region, popover region, 3D View
     context), undo / redo of both, two paintings, scene camera switch, user background images
  E  master switch "Show in 3D": hides camera, planes and compositor and brings them back, one undo step each way
  F  item 16: Send to Compositor as effect, nodes and by depth rendered with a real F12 and compared with
     flat-over-render pixels

    bforartists.exe --factory-startup --enable-event-simulate --python r9_paint_over_ux.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gui_common import *      # noqa: E402,F401,F403
from common import render_file_array      # noqa: E402
import gui_common as G         # noqa: E402

T = Test("r9_paint_over_ux")

FX = spike.FX_NAME
SHOW = {'REGISTER', 'UNDO'}


class FakeOp:
    """Stands in for an operator class to read the poll message an operator sets (poll_message_set cannot be read
    back from Python)."""
    msg = None

    @classmethod
    def poll_message_set(cls, msg):
        cls.msg = msg


def paint_block(flat, index=1, rows=(40, 120), cols=(40, 200), color=(1, 0, 0, 1)):
    a = np.zeros((flat.size[1], flat.size[0], 4), np.float32)
    a[rows[0]:rows[1], cols[0]:cols[1]] = color
    tl.paint_layer(flat, index, a)


def holders(flat):
    return [c.name for c in bpy.data.cameras if any(b.image == flat for b in c.background_images)]


def render_f12(v3):
    """A real F12 press over the 3D View; waits for the render job."""
    win = S["win"]
    x, y = v3.x + 200, v3.y + 200
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=x, y=y)
    win.event_simulate(type='F12', value='PRESS', x=x, y=y)
    win.event_simulate(type='F12', value='RELEASE', x=x, y=y)
    return x, y


def wait_render(timeout=90):
    t = 0.0
    yield 1.5
    while bpy.app.is_job_running('RENDER') and t < timeout:
        yield 0.5
        t += 0.5
    yield 1.0




class _N:
    """The data blocks the test works on, looked up again at every use: an undo or redo re-creates data blocks and
    leaves the Python references of the test dangling."""
    flat_name = None
    other_name = None

    @property
    def s(self):
        return bpy.context.scene

    @property
    def flat(self):
        return bpy.data.images[self.flat_name]

    @property
    def other(self):
        return bpy.data.images[self.other_name]

    @property
    def cd(self):
        return bpy.data.cameras["Cam"]

    @property
    def c2d(self):
        return bpy.data.cameras["Cam2"]

    @property
    def own(self):
        return bpy.data.images["own_bg"]


N = _N()

def viewport_red(v3):
    """Number of pure red pixels in a screenshot of the 3D View (the paint block of these tests is pure red; the
    scene has none)."""
    path = os.path.join(TMP, "r9_view.png")
    with bpy.context.temp_override(window=S["win"], area=v3, region=next(r for r in v3.regions if r.type == 'WINDOW')):
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
        bpy.ops.screen.screenshot(filepath=path)
    im = bpy.data.images.load(path)
    a = stack_min.get_pixels(im).copy()
    bpy.data.images.remove(im)
    r = next(r for r in v3.regions if r.type == 'WINDOW')
    a = a[r.y:r.y + r.height, r.x:r.x + r.width]
    return int(((a[..., 0] > 0.9) & (a[..., 1] < 0.1) & (a[..., 2] < 0.1)).sum())


def render_here(sd):
    """F12 of the test: a render started inside the Image Editor area shows Render Result in it, so the painting
    is put back (a user's F12 opens its own window and leaves the editor alone)."""
    keep = sd.image
    with ctx():
        bpy.ops.render.render()
    if keep is not None and keep.name in bpy.data.images:
        sd.image = bpy.data.images[keep.name]


def gen():
    register_addons()
    win, ie, v3 = find_areas()
    yield 0.5
    build_scene()
    N.s.render.filter_size = 0.01
    sd = S["space"]
    with ctx():
        bpy.ops.render.render()
    yield 0.5
    undo_push("setup done")
    yield 0.2

    # ------------------------------------------------------------------ A: operator panels
    names = [n for n in dir(bpy.ops.bfa_paint) if not n.startswith("_")]
    T.check("A the add-on's operators are registered", len(names) >= 12, str(names))
    allowed_visible = {"source", "use_existing", "method", "by_depth", "opacity", "near", "far", "bias",
                       "include_reference", "follow_camera", "shading"}
    for n in names:
        rna = getattr(bpy.ops.bfa_paint, n).get_rna_type()
        props = [p for p in rna.properties if p.identifier != "rna_type"]
        shown = [p for p in props if not p.is_hidden]
        T.check("A %s: has a description" % n, bool(rna.description.strip()), rna.description[:50])
        T.check("A %s: shows only artist-facing properties %s" % (n, [p.identifier for p in shown]),
                all(p.identifier in allowed_visible for p in shown), "")
        T.check("A %s: every shown property has a real name and a tooltip" % n,
                all(p.name and p.name != p.identifier and p.description.strip() for p in shown),
                str([p.identifier for p in shown if not p.description.strip() or p.name == p.identifier]))
        for hidden in ("image_name", "target"):
            if hidden in rna.properties:
                T.check("A %s: '%s' is hidden" % (n, hidden), rna.properties[hidden].is_hidden, "")

    # ------------------------------------------------------------------ B: insert into the open painting
    over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED')
    N.flat_name = stack_min.all_stacks()[-1].name
    sd.image = N.flat
    yield 0.4
    paint_block(N.flat)
    undo_push("painting ready")
    yield 0.2
    T.check("B the painting has a reference layer 'Render' and a paint layer", stack_min.layer_count(N.flat) == 2
            and stack_min.layer(N.flat, 0)["reference"] and stack_min.layer(N.flat, 0)["name"] == "Render")
    n_before = len(stack_min.all_stacks())

    # a different render: move the cube, render again, same size
    bpy.data.objects["BrightCube"].location.x = 0.6
    render_here(sd)
    yield 0.4
    new_arr = spike.render_pixels.render_pixels(N.s, raw=True)
    n_layers = stack_min.layer_count(N.flat)
    yield from undo_case(T, "B Pull Render into the open painting (same size)",
                         lambda: over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED'), expect_steps=1)
    over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED')
    yield 0.4
    ri = stack_min.reference_layer_index(N.flat)
    ref = stack_min.get_pixels(stack_min.layer(N.flat, ri)["image"])
    top = stack_min.layer_count(N.flat) - 1
    T.check("B same size: no second painting was made", len(stack_min.all_stacks()) == n_before)
    new_baked = spike.render_pixels.bake_display(N.s, new_arr)       # round 8: layers hold the picture as the scene shows it
    # Tolerance 2e-4 (was 1e-5): the pulled pixels travel through an EXR file written by `Image.save()` in stack_min.add_pull_layer,
    # whose default depth is 16 bit (half float). The measured max difference of this check is 3.9e-05 (log of the last run),
    # which is what half float gives for values near 0.08 (2^-11 relative = 4.9e-4 x 0.08 = 3.9e-5); a 32 bit file would restore 1e-5.
    # The cause is NOT proven by a 32 bit run (save_render applies the view transform, so it is no drop-in).
    T.check("B same size: two layers were added on top, a locked reference layer holding the new render and an empty Paint layer above it",
            stack_min.layer_count(N.flat) == n_layers + 2 and ri == top - 1 and int(stack_min.layer(N.flat, ri)["locked"])
            and np.abs(ref - new_baked).max() < 2e-4 and not stack_min.get_pixels(stack_min.layer(N.flat, top)["image"])[..., 3].any(),
            "max diff %.2g" % float(np.abs(ref - new_baked).max()))
    T.check("B same size: the Paint layer is the active one and the paint below is untouched",
            int(N.flat["bfa_paint"]["active"]) == top and stack_min.get_pixels(stack_min.layer(N.flat, 1)["image"])[60, 100, 0] == 1.0)
    T.check("B same size: the editor still shows the same painting", sd.image == N.flat)
    undo_push("pulled")
    yield 0.2

    yield from undo_case(T, "B Pull Composite into the open painting (same size)",
                         lambda: over(bpy.ops.bfa_paint.paint_over_render, source='COMPOSITE'), expect_steps=1)

    # different size: the picture is resampled to the painting
    N.s.render.resolution_x, N.s.render.resolution_y = 320, 180
    render_here(sd)
    yield 0.5
    small = spike.render_pixels.render_pixels(N.s, raw=True)
    T.check("B the second render really has another size", small.shape[:2] == (180, 320), str(small.shape))
    k = yield from undo_case(T, "B Pull Render with another size", lambda: over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED'),
                             expect_steps=1)
    sd.image = N.flat
    yield 0.3
    n_layers = stack_min.layer_count(N.flat)
    over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED')
    yield 0.5
    ri = stack_min.reference_layer_index(N.flat)
    T.check("B other size: two layers added, the reference layer is locked and has the painting's size",
            stack_min.layer_count(N.flat) == n_layers + 2 and stack_min.layer(N.flat, ri)["reference"] and stack_min.layer(N.flat, ri)["locked"]
            and tuple(stack_min.layer(N.flat, ri)["image"].size) == (480, 270), str(pcommon.describe(N.flat)))
    T.check("B other size: the painting keeps its size and the new Paint layer is active",
            tuple(N.flat.size) == (480, 270) and int(N.flat["bfa_paint"]["active"]) == stack_min.layer_count(N.flat) - 1,
            "%s active %s" % (tuple(N.flat.size), N.flat["bfa_paint"]["active"]))
    T.check("B other size: the paint is still where it was", stack_min.get_pixels(stack_min.layer(N.flat, 1)["image"])[60, 100, 0] == 1.0)
    undo_push("other size added")
    yield 0.2
    N.s.render.resolution_x, N.s.render.resolution_y = 480, 270
    render_here(sd)
    yield 0.4

    # Viewport (needs the 3D View: the 3D header button path creates a new painting, the operator in the Image
    # Editor inserts)
    def viewport_into_open():
        return over(bpy.ops.bfa_paint.paint_over_viewport)
    yield from undo_case(T, "B Pull Viewport into the open painting", viewport_into_open, expect_steps=1)
    render_here(sd)          # the viewport snapshot replaced Render Result
    yield 0.4

    # ------------------------------------------------------------------ C: an image without layers
    plain = bpy.data.images.new("Image Without Layers", 480, 270, alpha=True)
    sd.image = plain
    yield 0.4
    with ctx():
        for n in ("show_in_camera", "composite_over_render", "layers_to_camera_planes", "toggle_target", "toggle_visible_3d"):
            T.check("C image without layers: %s is disabled" % n, not getattr(bpy.ops.bfa_paint, n).poll())
        FakeOp.msg = None
        ok = spike._poll_stack(FakeOp, bpy.context)
        T.check("C image without layers: the poll message tells to convert", ok is False and "Convert to Layered Image" in (FakeOp.msg or ""), str(FakeOp.msg))
        T.check("C image without layers: Pull Render is still available", bpy.ops.bfa_paint.paint_over_render.poll())
    n0 = len(stack_min.all_stacks())
    over(bpy.ops.bfa_paint.paint_over_render, source='COMBINED')
    yield 0.4
    T.check("C image without layers: Pull Render makes a new layered image and shows it", len(stack_min.all_stacks()) == n0 + 1
            and stack_min.is_stack(sd.image) and sd.image != N.flat)
    sd.image = plain
    yield 0.3
    over(bpy.ops.image.bfa_make_layered, image=plain.name)
    yield 0.4
    T.check("C Convert to Layered Image: the image is a layered image now, Back to 3D is enabled",
            stack_min.is_stack(plain) and bpy.ops.bfa_paint.toggle_target.poll() is not None)
    sd.image = N.flat
    yield 0.3

    # ------------------------------------------------------------------ D: camera send / remove, every entry point
    bpy.data.images.new("own_bg", 8, 8)
    b0 = N.cd.background_images.new()
    b0.image = N.own
    N.cd.show_background_images = False
    undo_push("own background")
    yield 0.2
    entry_points = (("Image Editor window", lambda: ctx()),
                    ("Image Editor header (popover) region", lambda: G.ctx_region(ie, 'HEADER')),
                    ("tool shelf region", lambda: G.ctx_region(ie, 'TOOLS')),
                    ("3D View", lambda: ctx3d()))
    for label, mk in entry_points:
        def send(mk=mk):
            with mk():
                # the 3D View has no painting of its own: a script (or a future 3D header button) names it
                return bpy.ops.bfa_paint.show_in_camera('EXEC_DEFAULT', True,
                                                        **({"image_name": N.flat.name} if label == "3D View" else {}))
        def remove(mk=mk):
            with mk():
                return bpy.ops.bfa_paint.show_in_camera_remove('EXEC_DEFAULT', True)
        # the 3D View gives no Image Editor: the operators use the last painting / the one in a camera
        yield from undo_case(T, "D Send to Camera from the %s" % label, send, max_steps=1)
        send()
        yield 0.4
        undo_push("sent " + label)
        yield 0.1
        T.check("D %s: the painting is on the camera next to the user's image" % label, holders(N.flat) == [N.s.camera.data.name]
                and len(N.cd.background_images) == 2, str(holders(N.flat)))
        yield from undo_case(T, "D Remove from Camera from the %s" % label, remove, max_steps=1)
        remove()
        yield 0.4
        undo_push("removed " + label)
        yield 0.1
        T.check("D %s: removed from every camera, user's image and setting kept" % label,
                holders(N.flat) == [] and len(N.cd.background_images) == 1 and N.cd.background_images[0].image == N.own
                and N.cd.show_background_images is False, "%s show=%s" % (holders(N.flat), N.cd.show_background_images))

    # popover checkbox (toggle_target)
    def pop_toggle():
        with G.ctx_region(ie, 'HEADER'):
            return bpy.ops.bfa_paint.toggle_target('EXEC_DEFAULT', True, target='CAMERA', image_name=N.flat.name)
    yield from undo_case(T, "D popover checkbox Camera on", pop_toggle, max_steps=1)
    pop_toggle()
    yield 0.4
    undo_push("checkbox on")
    yield from undo_case(T, "D popover checkbox Camera off", pop_toggle, max_steps=1)
    pop_toggle()
    yield 0.4
    undo_push("checkbox off")
    T.check("D popover checkbox: off again, nothing left", holders(N.flat) == [] and N.cd.show_background_images is False)

    # scene camera switch + undo
    over(bpy.ops.bfa_paint.show_in_camera, image_name=N.flat.name)
    yield 0.4
    undo_push("sent for switch")
    bpy.data.cameras.new("Cam2")
    c2 = bpy.data.objects.new("Cam2", N.c2d)
    N.s.collection.objects.link(c2)
    N.s.camera = c2
    yield 1.0                                 # the follow handler runs from a timer, pushes its N.own undo step
    T.check("D scene camera switch: the entry moved to the new camera", holders(N.flat) == ["Cam2"], str(holders(N.flat)))
    over(bpy.ops.bfa_paint.show_in_camera_remove, image_name=N.flat.name)
    yield 0.5
    T.check("D remove after the switch: gone from both cameras", holders(N.flat) == [] and N.cd.show_background_images is False
            and N.c2d.show_background_images is False, str(holders(N.flat)))
    undo()
    yield 0.4
    T.check("D undo of the remove brings the entry back on the camera it was on", holders(N.flat) == ["Cam2"], str(holders(N.flat)))
    redo()
    yield 0.4
    T.check("D redo removes it again", holders(N.flat) == [], str(holders(N.flat)))
    N.s.camera = bpy.data.objects["Cam"]
    yield 0.6
    undo_push("camera back")

    # two paintings: the N.other one is open when Remove is pressed
    over(bpy.ops.bfa_paint.show_in_camera, image_name=N.flat.name)
    N.other_name = [f.name for f in stack_min.all_stacks() if f.name != N.flat_name][0]
    over(bpy.ops.bfa_paint.show_in_camera, image_name=N.other.name)
    sd.image = N.other
    yield 0.5
    with ctx():
        T.check("D two paintings: Remove from Camera is offered for the open one", bpy.ops.bfa_paint.show_in_camera_remove.poll())
        T.check("D two paintings: Remove All Paintings from Cameras is offered", bpy.ops.bfa_paint.camera_clear.poll())
    yield from undo_case(T, "D Remove All Paintings from Cameras", lambda: over(bpy.ops.bfa_paint.camera_clear), max_steps=1)
    over(bpy.ops.bfa_paint.camera_clear)
    yield 0.4
    T.check("D remove all: no painting on any camera", holders(N.flat) == [] and holders(N.other) == [] and len(N.cd.background_images) == 1
            and N.cd.show_background_images is False)
    undo_push("cleared")
    sd.image = N.flat
    yield 0.4

    # ------------------------------------------------------------------ E: master switch
    paint_block(N.flat)
    for t in ('CAMERA', 'PLANES', 'COMPOSITOR'):
        over(bpy.ops.bfa_paint.toggle_target, target=t, image_name=N.flat.name)
    yield 0.8
    undo_push("all three on")
    yield 0.2
    T.check("E all three targets are on", holders(N.flat) == ["Cam"] and bool(spike.find_planes(N.flat.name)) and spike.compositor_kind(N.flat, N.s) == 'DEPTH',
            "%s %s %s" % (holders(N.flat), len(spike.find_planes(N.flat.name)), spike.compositor_kind(N.flat, N.s)))
    yield from undo_case(T, "E master switch off (Show in 3D)", lambda: over(bpy.ops.bfa_paint.toggle_visible_3d), max_steps=1)
    over(bpy.ops.bfa_paint.toggle_visible_3d)
    yield 0.5
    planes = spike.find_planes(N.flat.name)
    T.check("E hidden: camera entry switched off, planes hidden, compositor emptied",
            all(not b.show_background_image for b in N.cd.background_images if b.image == N.flat) and all(o.hide_viewport and o.hide_render for o in planes)
            and spike.compositor_kind(N.flat, N.s) is None and N.flat.bfa_paint_over.visible_in_3d is False,
            "%s %s" % ([b.show_background_image for b in N.cd.background_images], spike.compositor_kind(N.flat, N.s)))
    T.check("E hidden: the checkboxes still read as on (settings are kept)",
            all(ui.target_state(N.flat, N.s, t) for t in ('CAMERA', 'PLANES', 'COMPOSITOR', 'DEPTH')))
    undo_push("hidden")
    yield 0.2
    yield from undo_case(T, "E master switch on again", lambda: over(bpy.ops.bfa_paint.toggle_visible_3d), max_steps=1)
    over(bpy.ops.bfa_paint.toggle_visible_3d)
    yield 0.6
    T.check("E shown again: camera, planes and the depth composite are back as they were",
            holders(N.flat) == ["Cam"] and all(not o.hide_viewport for o in spike.find_planes(N.flat.name))
            and spike.compositor_kind(N.flat, N.s) == 'DEPTH' and N.flat.bfa_paint_over.visible_in_3d, spike.compositor_kind(N.flat, N.s))
    for t in ('CAMERA', 'PLANES', 'COMPOSITOR'):
        over(bpy.ops.bfa_paint.toggle_target, target=t, image_name=N.flat.name)
    yield 0.6
    T.check("E everything removed again", holders(N.flat) == [] and not spike.find_planes(N.flat.name) and spike.compositor_kind(N.flat, N.s) is None
            and N.s.compositing_node_group is not None and not [n for n in N.s.compositing_node_group.nodes if n.name.startswith("BFA")])
    undo_push("all off")
    yield 0.3

    # ------------------------------------------------------------------ F: compositor, real F12
    N.s.render.filter_size = 0.01
    plain_render = render_file_array(N.s, "r9_plain")
    paint_block(N.flat)
    fl = tl.flatten_array(N.flat)
    expected = fl[..., :3] + plain_render[..., :3] * (1 - fl[..., 3:4])
    for method in ('EFFECT', 'SPLICE'):
        over(bpy.ops.bfa_paint.composite_over_render, image_name=N.flat.name, by_depth=False, method=method)
        yield 0.5
        undo()
        yield 0.4
        T.check("F %s: undo takes it out of the compositor" % method, spike.compositor_kind(N.flat, N.s) is None, str(spike.compositor_kind(N.flat, N.s)))
        redo()
        yield 0.6
        T.check("F %s: redo puts it back" % method, spike.compositor_kind(N.flat, N.s) == method, str(spike.compositor_kind(N.flat, N.s)))
        render_f12(v3)
        yield from wait_render()
        got = spike.render_pixels.render_pixels(N.s, raw=False)
        err = float(np.abs(got[..., :3] - expected).max())
        T.check("F %s by F12: the render equals flat-over-render" % method, err < 3e-3, "max err %.5f" % err)
        sh = v3.spaces.active.shading
        sh.type = 'MATERIAL'
        sh.use_compositor = 'ALWAYS'
        v3.spaces.active.region_3d.view_perspective = 'CAMERA'
        yield 3.0
        red_on = viewport_red(v3)
        over(bpy.ops.bfa_paint.composite_remove)
        yield 3.0
        red_off = viewport_red(v3)
        over(bpy.ops.bfa_paint.composite_over_render, image_name=N.flat.name, by_depth=False, method=method)
        yield 0.5
        sh.use_compositor = 'DISABLED'
        T.check("F %s in the viewport compositor: the paint shows (%d red pixels with, %d without)" % (method, red_on, red_off),
                red_on > 10 * max(red_off, 100), "")
        T.check("F %s: what the user finds where: %s" % (method, "Scene Properties > Compositor Effects" if method == 'EFFECT' else "Compositor nodes"),
                (spike._fx_find(N.s) is not None) if method == 'EFFECT' else (N.s.compositing_node_group.nodes.get(spike.NODE_OVER) is not None))
        over(bpy.ops.bfa_paint.composite_remove)
        yield 0.3
    over(bpy.ops.bfa_paint.composite_over_render, image_name=N.flat.name)         # default: by depth
    yield 0.5
    T.check("F Send to Compositor defaults to By Depth", spike.compositor_kind(N.flat, N.s) == 'DEPTH', str(spike.compositor_kind(N.flat, N.s)))
    over(bpy.ops.bfa_paint.composite_remove)
    yield 0.3


run_gen(T, gen)
