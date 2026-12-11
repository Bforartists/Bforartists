# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
"""b2: cost of the Paint Over depsgraph handler on a heavy scene (background mode).
Scene: a camera and N plain objects (N = 100 and 10000); a painting with planes (one painting, and ten paintings).
Measured: the handler called right after ONE object (not a plane, not the camera) was moved. The handler must
return at once (budget 0.2 ms per call on the 10k scene). Also checked: a relevant change (layer opacity) still
reaches the plane material, and a camera switch moves the Send to Camera entry to the new camera.
Run: bforartists.exe -b --factory-startup --python b2_handler_cost.py"""
import os
import sys
import time

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PL = os.path.dirname(HERE)
# BFA_LAYERS_DIR: another copy of the Layers add-on folder (e.g. a git archive of HEAD while it is being rewritten)
for p in (HERE, os.environ.get("BFA_LAYERS_DIR", os.path.join(PL, "py_layers")), os.path.join(PL, "proto")):
    if p not in sys.path:
        sys.path.insert(0, p)
from pcommon import Test   # noqa: E402
if os.environ.get("BFA_LAYERS_DIR"):      # pcommon put the working copy of the Layers add-on first: take the override back to the front
    sys.path.insert(0, os.environ["BFA_LAYERS_DIR"])

import bfa_paint_layers_spike as la    # noqa: E402
import bfa_paint_roundtrip_spike as rt   # noqa: E402

BUDGET_MS = 0.2
T = Test("b2_handler_cost")


def painting(name, size=64):
    flat = bpy.data.images.new(name, size, size, alpha=True, float_buffer=True)
    a = np.zeros((size, size, 4), np.float32)
    a[..., 0] = 1
    a[..., 3] = 1
    flat.pixels.foreach_set(a.ravel())
    bpy.ops.image.bfa_make_layered(image=name, as_reference=True, paint_layer=True)
    bpy.ops.image.bfa_layer_new(image=name)
    return flat


la.register()
rt.register()
sc = bpy.context.scene
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.location = (0, -10, 0)
cam.rotation_euler = (1.5708, 0, 0)
me = bpy.data.meshes.new("m")
me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])

for nobj, npaint in ((100, 1), (10000, 1), (10000, 10)):
    for o in [o for o in bpy.data.objects if o.name.startswith("obj")]:
        bpy.data.objects.remove(o)
    for i in range(nobj):
        sc.collection.objects.link(bpy.data.objects.new("obj%d" % i, me))
    for i in range(npaint):
        if bpy.data.images.get("P%d" % i) is None:
            painting("P%d" % i)
    with bpy.context.temp_override(scene=sc):
        bpy.ops.bfa_paint.layers_to_camera_planes(image_name="P0")
    rt.sync._signatures.clear()
    rt.sync._check_all(sc)
    o0 = bpy.data.objects["obj0"]
    n = 200
    spent = 0.0
    for i in range(n):
        o0.location.x = i * 0.01
        dg = bpy.context.evaluated_depsgraph_get()      # evaluates; dg.updates now lists o0
        t = time.perf_counter()
        rt.sync._depsgraph_post(sc, dg)
        spent += time.perf_counter() - t
    ms = spent / n * 1e3
    T.log("INFO %5d objects, %2d paintings (one with planes): handler call after moving one object %.4f ms" % (nobj, npaint, ms))
    T.check("%d objects, %d paintings: handler costs under %.1f ms when nothing relevant changed" % (nobj, npaint, BUDGET_MS), ms < BUDGET_MS, "%.4f ms" % ms)

# the buttons act on the last painting when no editor is open: keep only P0 for the rest of the test
for i in range(1, 10):
    p = bpy.data.images.get("P%d" % i)
    if p is not None:
        for L in list(rt.stack_min.layer(p, k)["image"] for k in range(rt.stack_min.layer_count(p))):
            bpy.data.images.remove(L)
        bpy.data.images.remove(p)
rt.sync.rescan(sc)

# a relevant change still gets through: the opacity of a layer of the painting with planes
flat = bpy.data.images["P0"]
mats = [m for m in bpy.data.materials if m.name.startswith(".P0.") and m.name.endswith(".Plane")]
lay = rt.stack_min.layer(flat, 2)["image"].name
bpy.ops.image.bfa_layer_set(image="P0", index=2, opacity=0.3)
rt.sync._depsgraph_post(sc, bpy.context.evaluated_depsgraph_get())
mat = bpy.data.materials.get("%s.Plane" % lay)
op_node = mat.node_tree.nodes.get("Opacity") if mat else None
T.check("a layer opacity change reaches the plane material (the handler still works)", op_node is not None and abs(op_node.outputs[0].default_value - 0.3) < 1e-5,
        op_node.outputs[0].default_value if op_node else "no material")

# Send to Camera follows a camera switch
bpy.ops.bfa_paint.show_in_camera(image_name="P0")
cam2 = bpy.data.objects.new("cam2", bpy.data.cameras.new("cam2"))
sc.collection.objects.link(cam2)
T.check("Send to Camera: entry on the first camera", [c.name for c in rt.camera_holders(flat)] == [cam.data.name])
sc.camera = cam2
rt.sync._depsgraph_post(sc, bpy.context.evaluated_depsgraph_get())
T.check("camera switch: the entry moved to the new camera",
        [c.name for c in rt.camera_holders(flat)] == [cam2.data.name], [c.name for c in rt.camera_holders(flat)])
bpy.ops.bfa_paint.show_in_camera_remove(image_name="P0")
T.check("Remove from Camera finds it", not rt.camera_holders(flat))
bpy.ops.bfa_paint.camera_planes_remove(image_name="P0")
T.check("Remove Planes leaves no unused plane material", not [m.name for m in bpy.data.materials if m.users == 0 and m.name.endswith(".Plane")],
        [(m.name, m.users) for m in bpy.data.materials if m.name.endswith(".Plane")])
T.done()
