# SPDX-FileCopyrightText: 2026 Bforartists Contributors
#
# SPDX-License-Identifier: GPL-2.0-or-later
# Item 3: viewport snapshot, headless attempts
import os, sys, traceback
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

reset()
s = make_scene(view="Standard")
print("paint.image_from_view poll headless:", bpy.ops.paint.image_from_view.poll())
try:
    r = bpy.ops.render.opengl(write_still=False, view_context=False)
    print("render.opengl ->", r)
    ri = bpy.data.images["Render Result"]
    print("Render Result size", tuple(ri.size))
    arr = render_pixels.render_pixels(s)
    print("pixels shape", None if arr is None else arr.shape, "max", None if arr is None else arr.max(), "mean", None if arr is None else arr.mean((0,1)))
except Exception:
    traceback.print_exc()
try:
    r = bpy.ops.bfa_paint.paint_over_viewport()
    print("paint_over_viewport ->", r)
    fl = [i for i in bpy.data.images if stack_min.is_stack(i)]
    print("flat images", [f.name for f in fl])
    if fl:
        L0 = stack_min.layer(fl[0], 0)
        print("layer0 stats", stack_min.get_pixels(L0["image"]).mean((0, 1)))
        # compare with the proper render
        full = render_array(s)
        print("vs full render: mean abs diff %.4f" % np.abs(stack_min.get_pixels(L0["image"]) - full).mean())
except Exception:
    traceback.print_exc()
# GPU offscreen
try:
    import gpu
    off = gpu.types.GPUOffScreen(64, 64)
    print("GPUOffScreen created", off)
except Exception as e:
    print("GPUOffScreen failed:", repr(e))
