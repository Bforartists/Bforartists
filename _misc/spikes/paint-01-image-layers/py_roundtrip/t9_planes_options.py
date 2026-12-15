# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Item 15: planes options Follow Camera and Shading (Flat / Lit), headless, EEVEE.
"""Planes options, both plane methods (Geometry Nodes and Drivers):

- Flat shading renders the painting as painted: the planes over the scene equal "flat over render" (the same
  comparison r1 makes for every plane method).
- Lit shading reacts to the scene lights: the paint pixels change when the sun gets stronger, the flat ones do not.
- Follow Camera off keeps the world-space corners of the planes fixed when the camera moves or another camera
  becomes the scene camera; on again puts them back on the camera frame. A depth edit while frozen moves the plane
  along the frozen camera axis.
Stage ``T9_STAGE=build`` saves ``tmp_ux/t9_cycles.blend`` for the Cycles check in a
vanilla Blender (t9c_cycles.py)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rcommon                    # noqa: E402
from rcommon import *             # noqa: E402,F401,F403
from mathutils import Vector      # noqa: E402

CYC = r"D:\bfa_wt\paint-spike\tmp_ux\t9_cycles.blend"


def setup():
    """Painting with two paint layers of big solid blocks (interior pixels stay clear of the edges, where a path
    tracer's pixel grid differs from the plane's by up to a pixel)."""
    reset()
    s = make_scene()
    s.render.filter_size = 0.01
    bpy.ops.render.render()
    bpy.ops.bfa_paint.paint_over_render()
    flat = stack_min.all_stacks()[0]
    a = np.zeros((270, 480, 4), np.float32)
    a[40:140, 40:200] = (1, 0, 0, 1)
    tl.paint_layer(flat, 1, a)
    b = np.zeros((270, 480, 4), np.float32)
    b[150:250, 280:440] = (0, 0.8, 0, 1)
    tl.add_layer(flat, "P2", b)
    tl.flatten(flat)
    return s, flat


def paint_mask(flat):
    fl = tl.flatten_array(flat)
    return fl[..., 3] > 0.99


def mean_over(out, mask):
    return out[..., :3][mask].mean(axis=0)


def quads_key(flat, s):
    return [tuple(round(c, 5) for v in q for c in v) for q in plane_quads(flat, s)]


def set_opt(flat, **kw):
    for k, v in kw.items():
        setattr(flat.bfa_paint_over, k, v)
    bpy.context.view_layer.update()          # the depsgraph handler applies the option


if __name__ == "__main__":
    for method in ('NODES', 'DRIVERS'):
        s, flat = setup()
        bpy.ops.bfa_paint.layers_to_camera_planes(image_name=flat.name, near=1.5, far=5.5, bias=0.0, method=method)
        print("=== method", method)
        # ---- Flat = the painting
        err, mean, out, exp = render_both(s, flat, "flat")
        check("%s Flat: planes over the scene equal flat-over-render" % method, err < 2.5e-3, "max err %.5f" % err)
        # ---- Lit reacts to the sun, Flat does not
        mask = paint_mask(flat)
        sun = bpy.data.objects["Sun"].data
        sun.energy = 3.0
        flat_a = mean_over(render_file_array(s, "fa"), mask)
        sun.energy = 9.0
        flat_b = mean_over(render_file_array(s, "fb"), mask)
        check("%s Flat: a stronger sun changes nothing on the painting" % method, np.abs(flat_a - flat_b).max() < 1e-3,
              "%s -> %s" % (flat_a.round(4), flat_b.round(4)))
        set_opt(flat, shading='LIT')
        mats = [bpy.data.materials.get("%s.Plane" % stack_min.layer(flat, i)["image"].name) for i in (1, 2)]
        check("%s Lit: the plane materials switched (Lit value 1)" % method,
              all(m.node_tree.nodes["Lit"].outputs[0].default_value == 1.0 for m in mats if m is not None))
        sun.energy = 3.0
        lit_a = mean_over(render_file_array(s, "la"), mask)
        sun.energy = 9.0
        lit_b = mean_over(render_file_array(s, "lb"), mask)
        check("%s Lit: a stronger sun makes the paint brighter" % method, (lit_b > lit_a * 1.5).any(),
              "%s -> %s" % (lit_a.round(4), lit_b.round(4)))
        sun.energy = 3.0
        set_opt(flat, shading='FLAT')
        err, mean, out, exp = render_both(s, flat, "flat again")
        check("%s Flat again: back to the painting" % method, err < 2.5e-3, "max err %.5f" % err)
        # ---- Follow Camera off
        set_opt(flat, follow_camera=False)
        q0 = quads_key(flat, s)
        cam = s.camera
        cam.location.x += 1.3
        cam.rotation_euler.z += 0.25
        cam.data.lens = 35
        bpy.context.view_layer.update()
        q1 = quads_key(flat, s)
        check("%s Follow Camera off: the planes stayed where they were when the camera moved" % method, q0 == q1,
              "max corner move %.2e" % max(abs(a - b) for x, y in zip(q0, q1) for a, b in zip(x, y)))
        dev, n = corner_dev(flat, s)
        check("%s Follow Camera off: they no longer fill the moved camera" % method, dev > 0.05, "dev %.3f" % dev)
        c2d = bpy.data.cameras.new("Cam2")
        c2 = bpy.data.objects.new("Cam2", c2d)
        s.collection.objects.link(c2)
        c2.location = (3, -5, 2)
        s.camera = c2
        bpy.context.view_layer.update()
        q2 = quads_key(flat, s)
        check("%s Follow Camera off: another scene camera does not move them" % method, q0 == q2)
        # depth edit while frozen
        s.camera = cam
        cam.location.x -= 1.3
        cam.rotation_euler.z -= 0.25
        cam.data.lens = 50
        bpy.context.view_layer.update()
        spike.sync.set_settings(flat, 3.0, 7.0, 0.0)
        flat.update_tag()
        bpy.context.view_layer.update()
        q3 = quads_key(flat, s)
        check("%s Follow Camera off: a depth edit moves the planes" % method, q3 != q0)
        # frozen camera = the camera as it was when Follow went off (q0 time): location (0,-7,.5)
        dists = sorted(round(((Vector(q[0:3]) + Vector(q[3:6]) + Vector(q[6:9]) + Vector(q[9:12])) / 4
                              - Vector((0, -7, 0.5))).length, 3) for q in q3)
        check("%s Follow Camera off: depths are measured from the frozen camera (Near 3, Far 7)" % method,
              abs(dists[0] - 3.0) < 1e-2 and abs(dists[-1] - 7.0) < 1e-2, str(dists))
        # ---- on again
        set_opt(flat, follow_camera=True)
        dev, n = corner_dev(flat, s)
        check("%s Follow Camera on again: the planes fill the camera frame" % method, dev < 1e-4, "dev %.2e, %d quads" % (dev, n))
        check("%s Follow Camera on again: the snapshot is dropped" % method, spike.sync.SNAPSHOT not in flat)
        # ---- save the file for the Cycles check
        if method == 'NODES' and os.environ.get("T9_STAGE") == "build":
            spike.sync.set_settings(flat, 1.5, 5.5, 0.0)        # in front of the scene, as the other checks have it
            set_opt(flat, follow_camera=True, shading='FLAT')
            stack_min.refresh()
            bpy.ops.image.bfa_layers_pack(image=flat.name)
            bpy.ops.wm.save_as_mainfile(filepath=CYC, check_existing=False)
            print("saved", CYC)
    finish("t9")
