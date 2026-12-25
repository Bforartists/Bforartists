# SPDX-License-Identifier: GPL-2.0-or-later
"""The plain image character with every picture scaled so that its longer side is N pixels (512, 1024, 2048) -> blend/perf/px_N.blend and .json"""
import os, shutil
import bpy
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for n in (512, 1024, 2048):
    bpy.ops.wm.open_mainfile(filepath=os.path.join(W, "blend", "simple", "flat_image.blend"))
    for img in bpy.data.images:
        w, h = img.size
        if w and h:
            img.pixels[0]          # read it before scaling
            k = n / max(w, h)
            img.scale(max(1, round(w * k)), max(1, round(h * k)))
            img.pack()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(W, "blend", "perf", "px_%d.blend" % n), compress=True)
    shutil.copy(os.path.join(W, "blend", "simple", "flat_image.json"), os.path.join(W, "blend", "perf", "px_%d.json" % n))
